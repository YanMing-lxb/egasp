"""命令行入口，支持交互式和非交互式查询。

rich（表格/颜色/交互提示）与 logging 都按需延迟导入：非交互 JSON 查询与标量
计算路径不加载 rich。
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Any

from egasp._abi_contract import REGISTRY, ContractRegistry, PropertyKind
from egasp._properties import PROPERTY_NAMES, PhaseStatus
from egasp.exceptions import EGASPError, InvalidInputError, PropertyOutOfRangeError
from egasp.mixture import Mixture
from egasp.validate import (
    normalize_temperature_unit,
    temperature_offset,
    validate_concentration,
)
from egasp.version import __project_name__, __version__

_CLI_QUERY_TYPES = {"volume": "volume", "v": "volume", "mass": "mass", "m": "mass"}
# CLI 子命令：必须以首参数出现，其余参数仍走既有物性查询路径。
STARCCM_SUBCOMMAND = "export-starccm"


def normalize_query_type(value: str) -> str:
    """CLI 参数别名归一化（v/m → volume/mass）；核心 API 只接受规范值。"""
    if not isinstance(value, str):
        raise InvalidInputError(f"无效浓度类型 {value!r}，支持的值: volume/v/mass/m")
    normalized = _CLI_QUERY_TYPES.get(value.strip().lower())
    if normalized is None:
        raise InvalidInputError(f"无效浓度类型 {value!r}，支持的值: volume/v/mass/m")
    return normalized


# JSON 结构版本号；字段一旦不兼容变更需递增。
JSON_SCHEMA_VERSION = 2
# 退出码约定：1 输入/范围等用户错误，2 argparse 用法错误，3 内部错误，130 中断。
EXIT_USER_ERROR = 1
EXIT_INTERNAL_ERROR = 3
EXIT_INTERRUPTED = 130


class _LazyConsole:
    """延迟加载 rich.console.Console 的代理：只有真正输出表格/横幅时才导入 rich。"""

    def __init__(self, *, stderr: bool = False) -> None:
        self._stderr = stderr
        self._console: Any = None

    def _load(self) -> Any:
        if self._console is None:
            from rich.console import Console

            self._console = Console(stderr=self._stderr)
        return self._console

    def __getattr__(self, name: str) -> Any:
        return getattr(self._load(), name)


class _LazyPrompt:
    """延迟加载 rich.prompt.Prompt；保留模块级 ``Prompt.ask`` 便于测试替换。"""

    @staticmethod
    def ask(*args: Any, **kwargs: Any) -> str:
        from rich.prompt import Prompt

        return Prompt.ask(*args, **kwargs)


console = _LazyConsole()  # 结果展示（stdout）
error_console = _LazyConsole(stderr=True)  # 错误与诊断（stderr），避免污染 JSON/管道输出
Prompt = _LazyPrompt

_verbose = False


def _logger() -> Any:
    """延迟导入 logging 并返回 egasp CLI 日志器。"""
    import logging

    return logging.getLogger("egasp")


# ---------------------------------------------------------------------------
# 展示层常量：属性中文标签 + 单位（CLI / 表格 / JSON 共用）
# ---------------------------------------------------------------------------


_BASE_DISPLAY: dict[str, tuple[str, str]] = {
    "mass": ("质量浓度", "fraction"),
    "volume": ("体积浓度", "fraction"),
    # 温度类属性随查询单位在 °C / K 间切换，单位由 _result_units 填充，这里只占位。
    "valid_min": ("有效下界", ""),
    "valid_max": ("有效上界", ""),
    "freezing_point": ("冰点", ""),
    "boiling_point": ("沸点", ""),
}
_SINGLE_ROW_CODES: tuple[tuple[str, str], ...] = (
    ("mass", "rho"),
    ("volume", "cp"),
    ("freezing_point", "k"),
    ("boiling_point", "mu"),
    ("h", "s"),
)
_TEMP_UNIT_SUFFIX = {"C": "°C", "K": "K"}


def build_display_tables(
    registry: ContractRegistry = REGISTRY,
) -> tuple[dict[str, tuple[str, str]], dict[str, str], list[tuple[str, str]], tuple[tuple[str, str], ...]]:
    """从注册表构建 CLI 展示表；模块常量只是默认注册表的缓存。"""
    by_code = registry.property_by_code
    thermal = [spec for spec in registry.properties if spec.kind is PropertyKind.THERMAL]
    display = {
        **_BASE_DISPLAY,
        "freezing_point": (by_code["tf"].zh, ""),
        "boiling_point": (by_code["tb"].zh, ""),
        **{spec.code: (spec.zh, spec.si_unit) for spec in thermal},
    }
    formats = {
        "mass": ".4f",
        "volume": ".4f",
        "valid_min": ".2f",
        "valid_max": ".2f",
        "freezing_point": ".2f",
        "boiling_point": ".2f",
        **{spec.code: spec.cli_format for spec in thermal},
    }
    multi_cols = [(spec.code, spec.cli_format) for spec in thermal]
    single_rows = tuple((left, by_code[right].code) for left, right in _SINGLE_ROW_CODES)
    return display, formats, multi_cols, single_rows


_DISPLAY, _SINGLE_FORMATS, _MULTI_COLS, _SINGLE_ROWS = build_display_tables()

# JSON 记录字段顺序：温度/相态自描述 + 有效域/物理相界 + State 的统一六物性顺序
_PAYLOAD_KEYS = (
    "temperature",
    "phase_status",
    "mass",
    "volume",
    "valid_min",
    "valid_max",
    "freezing_point",
    "boiling_point",
    *PROPERTY_NAMES,
)
_TEMPERATURE_FIELDS = ("valid_min", "valid_max", "freezing_point", "boiling_point")

_BANNER_RULE = "-----+--------------------------------------------+-----"
_BANNER_WIDTH = 59


def _fmt(value: float | None, format_str: str) -> str:
    """None/NaN/Inf 统一显示为 N/A，否则按格式串渲染。"""
    if value is None or not math.isfinite(value):
        return "N/A"
    return f"{value:{format_str}}"


# ---------------------------------------------------------------------------
# argparse 类型校验器
# ---------------------------------------------------------------------------


def _conc_value(text: str) -> float:
    """解析浓度；浓度范围 0–1（小数分数）。"""
    try:
        value = float(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"浓度必须是数字，得到 {text!r}") from exc
    try:
        validate_concentration(value)
    except EGASPError as exc:
        raise argparse.ArgumentTypeError(f"浓度 {text!r} 非法：{exc!s}") from exc
    return value


def _temp_value(text: str) -> float:
    """解析温度数值；范围校验在确定单位后统一进行（支持 K 输入）。"""
    try:
        return float(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"温度必须是数字，得到 {text!r}") from exc


def _temp_bounds(unit: str) -> tuple[float, float]:
    """按已规范化温度单位返回输入单位的模型温度域边界（来自数据契约）。"""
    from egasp._datasets import get_dataset

    lo_c, hi_c = get_dataset("tp5").temperature_domain_c
    offset = temperature_offset(unit)
    return lo_c + offset, hi_c + offset


def _validate_temp(value: float, unit: str) -> None:
    """按输入单位做有效域检查；报错保留输入单位与原始数值，不回显换算后的浮点尾数。"""
    lo, hi = _temp_bounds(unit)
    label = f"温度({_TEMP_UNIT_SUFFIX[unit]})"
    if not math.isfinite(value):
        raise InvalidInputError(f"{label} 必须是有限数值，得到 {value!r}")
    if value < lo or value > hi:
        # 显示用边界去掉 °C→K 换算带来的浮点尾数（223.14999999999998 → 223.15）；
        # 判定仍用未舍入的精确边界。
        raise PropertyOutOfRangeError(value, round(lo, 10), round(hi, 10), param=label)


def _validate_temps(temps: list[float], unit: str) -> None:
    """逐项校验 CLI 温度输入（按输入单位，不折算回 °C）。"""
    for temp in temps:
        _validate_temp(temp, unit)


# ---------------------------------------------------------------------------
# 表格输出
# ---------------------------------------------------------------------------


def _result_units(unit: str) -> dict[str, str]:
    """生成属性 → 单位映射；温度类属性随单位切换。"""
    temp_unit = _TEMP_UNIT_SUFFIX[unit]
    return {
        key: temp_unit if key in _TEMPERATURE_FIELDS else unit_text for key, (_label, unit_text) in _DISPLAY.items()
    }


def print_single_table(result: dict[str, Any], unit: str) -> None:
    """单温度查询结果 — 双栏 rich 表格。"""
    from rich import box
    from rich.table import Table

    table = Table(
        show_header=True,
        header_style="bold dark_orange",
        box=box.ASCII_DOUBLE_HEAD,
        title="乙二醇水溶液查询结果",
    )
    for _ in range(2):
        table.add_column("属性", justify="left", style="cyan", no_wrap=True)
        table.add_column("单位", justify="left", style="magenta", no_wrap=True)
        table.add_column("数值", justify="left", style="green", no_wrap=True)

    units = _result_units(unit)
    for left, right in _SINGLE_ROWS:
        table.add_row(
            _DISPLAY[left][0],
            units[left],
            _fmt(result[left], _SINGLE_FORMATS[left]),
            _DISPLAY[right][0],
            units[right],
            _fmt(result[right], _SINGLE_FORMATS[right]),
        )

    console.print(table)
    console.print(
        "[dim]注：焓/熵 = 25 °C 处非零基准 h0/s0 + 显热积分，25 °C 处不为 0；同浓度下取差值计算吸放热与熵变。[/dim]"
    )


def print_multi_temp_table(results: list[dict[str, Any]], query_type: str, unit: str) -> None:
    """多温度查询结果 — 单张 rich 表格 + 固定属性脚注。

    脚注展示的是与输入口径相对的换算口径：用户按体积浓度查询时，
    脚注列出换算后的质量浓度（mass×100）；按质量浓度查询时列出
    换算后的体积浓度（volume×100）。标签与数值始终对应，请勿互换。
    """
    from rich import box
    from rich.table import Table

    normalized = normalize_query_type(query_type)
    conc_label = "质量浓度" if normalized == "volume" else "体积浓度"
    conc_value = results[0]["mass" if normalized == "volume" else "volume"] * 100
    freezing = results[0]["freezing_point"]
    boiling = results[0]["boiling_point"]

    table = Table(
        show_header=True,
        header_style="bold dark_orange",
        box=box.ASCII_DOUBLE_HEAD,
        title="乙二醇水溶液多温度查询结果",
    )
    temp_unit = _TEMP_UNIT_SUFFIX[unit]
    table.add_column(f"温度\n{temp_unit}", justify="right", style="cyan", no_wrap=True)
    for prop, _spec in _MULTI_COLS:
        label, u = _DISPLAY[prop]
        table.add_column(f"{label}\n{u}", justify="right", style="cyan", no_wrap=True)

    for res in results:
        row = [_fmt(res["temperature"], ".2f")]
        for prop, spec in _MULTI_COLS:
            row.append(_fmt(res[prop], spec))
        table.add_row(*row)

    console.print(table)
    console.print(
        f"[cyan]{conc_label}:[/cyan] [green]{conc_value:.2f}[/green] [red]%[/red]  "
        f"[magenta]冰点/沸点:[/magenta] [green]{_fmt(freezing, '.2f')}/{_fmt(boiling, '.2f')}[/green] "
        f"[red]{temp_unit}[/red]"
    )


# ---------------------------------------------------------------------------
# JSON 输出
# ---------------------------------------------------------------------------


def _clean(value: float | None) -> float | None:
    """保留 IEEE-754 双精度原值；None/NaN/Inf 转为 null（不引入十进制舍入误差）。"""
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _build_payload(
    results: list[dict[str, Any]],
    query_type: str,
    conc: float,
    temps: list[float],
    unit: str,
    dataset: str,
) -> dict[str, Any]:
    """构造机器可读的结构化结果。"""
    normalized = normalize_query_type(query_type)
    records = [
        {key: res[key] if key == "phase_status" else _clean(res[key]) for key in _PAYLOAD_KEYS} for res in results
    ]
    return {
        "schema_version": JSON_SCHEMA_VERSION,
        "dataset": dataset,
        "query": {
            "concentration_type": normalized,
            "concentration": conc,
            "temperature": temps if len(temps) > 1 else temps[0],
            "unit": unit,
        },
        "units": _result_units(unit),
        "results": records,
    }


# ---------------------------------------------------------------------------
# 查询执行
# ---------------------------------------------------------------------------


def _query_one(mix: Mixture, temp: float) -> dict[str, Any]:
    """单次查询并组装结果字典；相区内返回完整 State，相区外保留显式空值语义。"""
    if _verbose:
        _logger().debug(
            "物性查询，数据集=%s，体积分数=%g，温度=%g %s",
            mix.dataset,
            mix.volume_fraction,
            temp,
            mix.temperature_unit,
        )
    status = mix.phase_status(temp)
    base = {
        "temperature": temp,
        "phase_status": status,
        "mass": mix.mass_fraction,
        "volume": mix.volume_fraction,
        "valid_min": mix.valid_range[0],
        "valid_max": mix.valid_range[1],
        "freezing_point": mix.freezing_point,
        "boiling_point": mix.boiling_point,
    }
    if status is not PhaseStatus.SINGLE_PHASE:
        return {**base, **{name: None for name in PROPERTY_NAMES}}
    state = mix.state(T=temp)
    return {
        **base,
        "phase_status": state.phase_status,
        **{name: getattr(state, name) for name in PROPERTY_NAMES},
    }


# ---------------------------------------------------------------------------
# 非交互 CLI
# ---------------------------------------------------------------------------


class _ArgumentParser(argparse.ArgumentParser):
    """argparse 解析器：JSON 模式下把用法错误也输出为结构化错误。"""

    def __init__(self, *args: Any, json_errors: bool = False, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._json_errors = json_errors

    def error(self, message: str) -> None:
        if self._json_errors:
            print(
                json.dumps({"error": {"code": "usage_error", "message": message}}, ensure_ascii=False),
                file=sys.stderr,
            )
            raise SystemExit(2)
        super().error(message)


def _json_requested(argv: list[str]) -> bool:
    for index, arg in enumerate(argv):
        if arg == "--format":
            if index + 1 < len(argv) and argv[index + 1] == "json":
                return True
        elif arg == "--format=json":
            return True
    return False


def build_parser(*, rich_help: bool = True, json_errors: bool = False) -> argparse.ArgumentParser:
    """构造参数解析器；``rich_help=False`` 用标准库帮助格式（不导入 rich）。"""
    if rich_help:
        from rich_argparse import RawDescriptionRichHelpFormatter

        formatter_class: type[argparse.HelpFormatter] = RawDescriptionRichHelpFormatter
    else:
        formatter_class = argparse.RawDescriptionHelpFormatter
    parser = _ArgumentParser(
        prog="egasp",
        description=(
            "[i]乙二醇水溶液物性查询：密度/比热容/焓/熵/导热系数/动力粘度，附冰点、沸点。[/]\n"
            "[i]体积/质量浓度 0~1，温度 -50~125°C。[/]\n"
            "[i]子命令 export-starccm 导出 STAR-CCM+ Table(T) 物性表（见 egasp export-starccm -h）。[/]"
        ),
        formatter_class=formatter_class,
        json_errors=json_errors,
        epilog=(
            "示例:\n"
            "  egasp                            # 无参数，进入交互查询\n"
            "  egasp 25                         # 体积浓度 50%，25°C\n"
            "  egasp -qt mass -qv 0.3 10 20 30  # 质量浓度 30%，多温度查询\n"
            "  egasp -u K --format json 298.15  # 开尔文输入，JSON 输出\n"
            "  egasp --format json              # 省略温度默认 25°C（K 模式 298.15 K）\n"
            "  egasp -vb 25                     # 查询并输出 DEBUG 日志\n"
            "  egasp export-starccm 0.5 -o egw50.csv  # 导出 STAR-CCM+ Table(T) 物性表\n"
            "\n"
            "退出码: 0 成功 / 1 输入或范围错误 / 2 命令行用法错误 / 3 内部错误 / 130 中断\n"
            "JSON 输出: schema_version=2，results 每项含 temperature、phase_status、"
            "valid_min/valid_max、freezing_point/boiling_point 与全部物性；"
            '失败时 stderr 输出 {"error":{"code","message"}}。'
        ),
    )

    g_input = parser.add_argument_group("输入参数")
    g_output = parser.add_argument_group("输出选项")
    g_other = parser.add_argument_group("其他")

    g_input.add_argument(
        "-qt",
        "--query-type",
        choices=["volume", "v", "mass", "m"],
        default="volume",
        metavar="{volume,v,mass,m}",
        help="浓度类型：volume/v 体积浓度（默认）/ mass/m 质量浓度",
    )
    g_input.add_argument(
        "-qv",
        "--query-value",
        type=_conc_value,
        default=0.5,
        metavar="FRACTION",
        help="浓度小数分数（0~1），0.5 即 50%%，默认 0.5",
    )
    g_input.add_argument(
        "-u",
        "--unit",
        choices=["C", "c", "K", "k"],
        default="C",
        metavar="{C,K}",
        help="温度单位：C 摄氏度（默认）/ K 开尔文，大小写不敏感；冰点/沸点随单位切换",
    )
    g_input.add_argument(
        "query_temp",
        nargs="*",
        type=_temp_value,
        metavar="TEMP",
        help="查询温度，可传多个；省略时默认 25°C（K 模式 298.15 K）；"
        "单温度出双栏表，多温度出多温度表（°C -50~125，K 模式 223.15~398.15）",
    )

    g_output.add_argument(
        "--format",
        choices=["table", "json"],
        default="table",
        help="输出格式：table 终端表格（默认）/ json 结构化数据，便于脚本解析",
    )
    g_output.add_argument(
        "--verbose",
        "-vb",
        action="store_true",
        help="将 DEBUG 及以上级别的日志输出到标准错误",
    )

    g_other.add_argument(
        "--version",
        "-v",
        "-V",
        action="version",
        version=f"{__project_name__} {__version__}",
        help="显示版本号并退出",
    )
    return parser


def build_starccm_parser(*, rich_help: bool = True) -> argparse.ArgumentParser:
    """构造 ``egasp export-starccm`` 子命令解析器。"""
    if rich_help:
        from rich_argparse import RawDescriptionRichHelpFormatter

        formatter_class: type[argparse.HelpFormatter] = RawDescriptionRichHelpFormatter
    else:
        formatter_class = argparse.RawDescriptionHelpFormatter
    parser = _ArgumentParser(
        prog=f"egasp {STARCCM_SUBCOMMAND}",
        description=(
            "[i]导出 Simcenter STAR-CCM+ 的 Table(T) 物性表 CSV：温度列用 K，"
            "物性列固定为 rho, cp, k, mu（SI 单位）。[/]\n"
            "[i]温度网格为该浓度 valid_range 上的均匀笛卡尔网格（步长 ≤ 0.25 K，含两端点），"
            "可在 STAR-CCM+ 中勾选 Cubic Interpolation。[/]"
        ),
        formatter_class=formatter_class,
        epilog=(
            "示例:\n"
            "  egasp export-starccm 0.5                 # 体积分数 50%，写入 egasp-starccm-vf50.csv\n"
            "  egasp export-starccm 0.4 -o egw40.csv    # 指定输出文件\n"
            "\n"
            "STAR-CCM+ 设置: Tools > Tables > 右键 New Table > File Table 导入 CSV；\n"
            "Material Properties 的 Method 选 Table(T)，Input Table 选该表，\n"
            "Table: Temperature 选 T_K，Table: Data 分别选 rho/cp/k/mu，勾选 Cubic Interpolation。\n"
            "表外温度会被钳位到最近端点值，仿真后请检查全场温度是否在表温区内。"
        ),
    )
    parser.add_argument(
        "volume_fraction",
        type=_conc_value,
        metavar="VOLUME_FRACTION",
        help="体积分数（0~1 小数，0.5 即 50 vol%%）；TP5 数据集",
    )
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        metavar="CSV",
        help="输出 CSV 路径；省略时写入当前目录 egasp-starccm-vf<体积百分比>.csv",
    )
    parser.add_argument(
        "--verbose",
        "-vb",
        action="store_true",
        help="将 DEBUG 及以上级别的日志输出到标准错误",
    )
    return parser


def export_starccm_main(argv: list[str]) -> int:
    """``egasp export-starccm`` 子命令入口。"""
    from egasp._starccm import default_starccm_filename, write_starccm_table

    want_help = any(arg in ("-h", "--help") for arg in argv)
    parser = build_starccm_parser(rich_help=want_help)
    args = parser.parse_args(argv)
    if args.verbose:
        from egasp.logger_config import setup_logger

        setup_logger(True)
    output = args.output if args.output is not None else default_starccm_filename(args.volume_fraction)
    try:
        info = write_starccm_table(args.volume_fraction, output)
    except EGASPError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return EXIT_USER_ERROR
    except KeyboardInterrupt:
        print("\n已中断", file=sys.stderr)
        return EXIT_INTERRUPTED
    except Exception:
        _logger().exception("内部错误:")
        print("错误: 内部错误：详情见日志（加 -vb 可查看调试输出）", file=sys.stderr)
        return EXIT_INTERNAL_ERROR
    print(
        f"已导出 STAR-CCM+ Table(T) 物性表: {info.path}（体积分数 {info.volume_fraction * 100:g}%，"
        f"{info.row_count} 行，T {info.temperature_min_k:.4f}–{info.temperature_max_k:.4f} K，"
        f"步长 {info.step_k:.6f} K，列 {','.join(info.columns)}）"
    )
    return 0


def _banner_console() -> Any:
    """创建横幅控制台并打印品牌名与分隔线（rich 在此按需导入）。"""
    from rich.console import Console

    banner = Console(width=_BANNER_WIDTH)
    banner.print(f"\n[bold green]{__project_name__}[/bold green]", justify="center")
    banner.print(_BANNER_RULE)
    return banner


def cli_main(args: argparse.Namespace, mix: Mixture) -> int:
    unit = normalize_temperature_unit(args.unit)
    # 与 Excel 保持一致：省略温度时默认 25 °C（K 模式 298.15 K）。
    temps = args.query_temp or [25.0 + temperature_offset(unit)]
    _validate_temps(temps, unit)
    results = [_query_one(mix, temp) for temp in temps]

    if args.format == "json":
        payload = _build_payload(results, args.query_type, args.query_value, temps, unit, mix.dataset)
        print(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False))
        return 0

    banner_console = _banner_console()
    banner_console.print(f"查询类型: {normalize_query_type(args.query_type)}")
    banner_console.print(f"查询浓度: {args.query_value}（小数分数）")
    banner_console.print(f"查询温度: {temps} {_TEMP_UNIT_SUFFIX[unit]}")
    banner_console.print(_BANNER_RULE)

    if len(results) > 1:
        print_multi_temp_table(results, args.query_type, unit)
    else:
        print_single_table(results[0], unit)

    return 0


# ---------------------------------------------------------------------------
# 交互式模式
# ---------------------------------------------------------------------------


def _ask_query_type() -> str:
    while True:
        value = Prompt.ask("[bold]1. 浓度类型 [dim](volume/v/mass/m)[/]", default="volume")
        try:
            return normalize_query_type(value)
        except InvalidInputError:
            console.print("[red]无效类型，请输入 volume/v/mass/m[/red]")


def _ask_validated(prompt: str, label: str, check: Any, *, default: str | None = None) -> float:
    """循环提示输入数字直到 check 通过，返回用户输入的原始数值。"""
    while True:
        raw = Prompt.ask(prompt) if default is None else Prompt.ask(prompt, default=default)
        try:
            value = float(raw)
        except ValueError:
            console.print(f"[red]{label}必须是数字，请重新输入[/red]")
            continue
        try:
            check(value)
        except EGASPError as exc:
            console.print(f"[red]{exc!s}，请重新输入[/red]")
            continue
        return value


def _ask_concentration() -> float:
    return _ask_validated(
        "[bold]2. 输入浓度 [dim](小数分数，0.5 即 50%)[/]",
        "浓度",
        validate_concentration,
        default="0.5",
    )


def _ask_unit() -> str:
    while True:
        value = Prompt.ask("[bold]0. 温度单位 [dim](C/K)[/]", default="C")
        try:
            return normalize_temperature_unit(value)
        except InvalidInputError:
            console.print("[red]无效单位，请输入 C 或 K[/red]")


def _ask_temperature(unit: str) -> float:
    lo, hi = _temp_bounds(unit)

    def _check(value: float) -> None:
        _validate_temp(value, unit)

    prompt = f"[bold]3. 输入温度 [dim]({lo:g}~{hi:g} {_TEMP_UNIT_SUFFIX[unit]})[/]"
    return _ask_validated(prompt, "温度", _check)


def input_main() -> int:
    if not sys.stdin.isatty():
        raise InvalidInputError("非交互环境不支持无参数交互模式；请传入查询参数（见 egasp -h）")
    input_console = _banner_console()

    try:
        unit = _ask_unit()
        input_console.print(f"[green]✓ 温度单位: {unit}（{_TEMP_UNIT_SUFFIX[unit]}）[/]")
        while True:
            query_type = _ask_query_type()
            input_console.print(f"[green]✓ 已选择类型: {query_type}[/]")
            query_value = _ask_concentration()
            input_console.print(f"[green]✓ 浓度已确认: {query_value}[/]")
            query_temp = _ask_temperature(unit)
            input_console.print(f"[green]✓ 温度已确认: {query_temp}{_TEMP_UNIT_SUFFIX[unit]}[/]\n")

            mix = Mixture(
                query_value,
                fraction_type=query_type,
                dataset="tp5",
                temperature_unit=unit,
            )
            result = _query_one(mix, query_temp)
            input_console.print(f"{_BANNER_RULE}\n")
            print_single_table(result, unit)

            again = Prompt.ask("[green]是否继续查询？[dim](y/N)[/]", default="n").strip().lower()
            if again not in ("y", "yes"):
                break
            input_console.print()

        return 0
    except KeyboardInterrupt:
        error_console.input("\n[yellow]已中断，按回车退出...[/]")
        return EXIT_INTERRUPTED
    except Exception:
        _logger().exception("程序发生异常:")
        error_console.input("[red]程序运行出错，按回车退出...[/red]")
        return EXIT_INTERNAL_ERROR


# ---------------------------------------------------------------------------
# 分发入口
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    """按是否提供参数分发查询。"""
    global _verbose
    raw = sys.argv[1:] if argv is None else argv
    if raw and raw[0] == STARCCM_SUBCOMMAND:
        return export_starccm_main(raw[1:])

    want_help = any(arg in ("-h", "--help") for arg in raw)
    json_requested = _json_requested(raw)
    parser = build_parser(rich_help=want_help, json_errors=json_requested)
    args = parser.parse_args(raw)
    _verbose = bool(args.verbose)
    json_mode = args.format == "json" and bool(raw)

    if args.verbose:
        from egasp.logger_config import setup_logger

        setup_logger(True)

    def _emit_error(code: str, message: str) -> None:
        if json_mode:
            print(json.dumps({"error": {"code": code, "message": message}}, ensure_ascii=False), file=sys.stderr)
        else:
            error_console.print(f"[red]错误:[/red] {message}")

    try:
        if not raw:
            return input_main()
        unit = normalize_temperature_unit(args.unit)
        mix = Mixture(
            args.query_value,
            fraction_type=normalize_query_type(args.query_type),
            dataset="tp5",
            temperature_unit=unit,
        )
        return cli_main(args, mix)
    except EGASPError as exc:
        _emit_error(exc.code, str(exc))
        return EXIT_USER_ERROR
    except KeyboardInterrupt:
        if json_mode:
            _emit_error("interrupted", "已中断")
        else:
            error_console.print("\n[yellow]已中断[/yellow]")
        return EXIT_INTERRUPTED
    except Exception:
        _logger().exception("内部错误:")
        _emit_error("internal_error", "内部错误：详情见日志（加 -vb 可查看调试输出）")
        return EXIT_INTERNAL_ERROR


if __name__ == "__main__":
    sys.exit(main())
