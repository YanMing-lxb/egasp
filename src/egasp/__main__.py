"""命令行入口，支持交互式和非交互式查询。

rich（表格/颜色/交互提示）与 logging 都按需延迟导入：非交互 JSON 查询与标量
计算路径不加载 rich。
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import unicodedata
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
# CLI 子命令：必须以首参数出现，其余参数走既有物性查询路径；starccm / ccm 互为别名。
STARCCM_SUBCOMMAND = "starccm"
STARCCM_SUBCOMMANDS = ("starccm", "ccm")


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

            self._console = Console(stderr=self._stderr, width=_LAYOUT_WIDTH)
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

_BANNER_WIDTH = 74
# 统一终端版心宽度（74 列）与日志级别前缀宽度（9 列），与 PyTeXMK 风格对齐。
_LAYOUT_WIDTH = _BANNER_WIDTH
_LOG_PREFIX_WIDTH = 9
# 单温度表中浓度以小数分数展示，不追加 fraction 单位词。
_NO_UNIT_KEYS = frozenset({"mass", "volume"})


def _display_width(text: str) -> int:
    """按终端显示列数计算字符串宽度（东亚宽字符计 2 列）。"""
    return sum(2 if unicodedata.east_asian_width(ch) in {"W", "F"} else 1 for ch in text)


def _wrap_display(text: str, width: int) -> list[str]:
    """按终端显示宽度硬折行；``\\n`` 视为强制换行。"""
    rows: list[str] = []
    for segment in str(text).split("\n"):
        current = ""
        current_width = 0
        for char in segment:
            char_width = 2 if unicodedata.east_asian_width(char) in {"W", "F"} else 1
            if current and current_width + char_width > width:
                rows.append(current)
                current = ""
                current_width = 0
            current += char
            current_width += char_width
        rows.append(current)
    return rows or [""]


def _fmt(value: float | None, format_str: str) -> str:
    """None/NaN/Inf 统一显示为 N/A，否则按格式串渲染。"""
    if value is None or not math.isfinite(value):
        return "N/A"
    return f"{value:{format_str}}"


def _print_rule(char: str = "=", style: str = "bold green") -> None:
    """打印固定 74 列满宽分隔线。"""
    console.print(char * _LAYOUT_WIDTH, style=style)


def _print_title(title: str) -> None:
    """打印上下一对满宽 ``=`` 分隔线 + 居中标题。"""
    _print_rule()
    console.print(title, style="bold green", justify="center")
    _print_rule()


def _print_kv(
    label: str,
    value: str,
    *,
    label_width: int = 14,
    value_style: str = "green",
    wrap: bool = True,
) -> None:
    """打印 ``标签 : 值`` 行；标签按显示宽度补空格，值超宽时续行缩进到值列。"""
    from rich.text import Text

    label_pad = " " * max(0, label_width - _display_width(label))
    prefix = f"  {label}{label_pad} : "
    value_width = max(10, _LAYOUT_WIDTH - _display_width(prefix))
    chunks = _wrap_display(value, value_width) if wrap else [str(value)]
    indent = " " * _display_width(prefix)
    for index, chunk in enumerate(chunks):
        line = Text()
        if index == 0:
            line.append("  ")
            line.append(label + label_pad, style="bold cyan")
            line.append(" : ", style="dim")
        else:
            line.append(indent)
        line.append(chunk, style=value_style)
        if wrap:
            console.print(line)
        else:
            console.print(line, soft_wrap=True)


def _print_note(lines: tuple[str, ...]) -> None:
    """打印固定宽度脚注（暗灰，续行与正文列对齐）。"""
    from rich.text import Text

    console.print()
    for line_index, text in enumerate(lines):
        prefix = "  注 : " if line_index == 0 else "       "
        indent = " " * _display_width(prefix)
        for chunk_index, chunk in enumerate(_wrap_display(text, _LAYOUT_WIDTH - _display_width(prefix))):
            lead = prefix if (line_index == 0 and chunk_index == 0) else indent
            console.print(Text(lead + chunk, style="dim"))


def _print_success(message: str) -> None:
    """打印成功提示行（先空一行）。"""
    from rich.text import Text

    console.print()
    console.print(Text(f"  [√] {message}", style="bold green"))


def _print_error(message: str, *, hint: str | None = None) -> None:
    """向标准错误打印对齐的红色错误块；JSON 模式不调用本函数。"""
    from rich.text import Text

    prefix = "  [✕] 错误: "
    chunks = _wrap_display(message, max(10, _LAYOUT_WIDTH - _display_width(prefix)))
    error_console.print(Text(prefix + chunks[0], style="bold red"))
    indent = " " * _display_width(prefix)
    for chunk in chunks[1:]:
        error_console.print(Text(indent + chunk, style="bold red"))
    if hint:
        hint_prefix = "      提示: "
        hint_indent = " " * _display_width(hint_prefix)
        for index, chunk in enumerate(_wrap_display(hint, max(10, _LAYOUT_WIDTH - _display_width(hint_prefix)))):
            lead = hint_prefix if index == 0 else hint_indent
            error_console.print(Text(lead + chunk, style="dim cyan"))


def _print_interrupted() -> None:
    """打印用户中断提示。"""
    from rich.text import Text

    error_console.print(Text("\n  [!] 已中断", style="bold yellow"))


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
    """单温度查询结果 — 双栏 rich 表格（属性 + 数值，单位附在属性标签后）。"""
    from rich import box
    from rich.table import Table
    from rich.text import Text

    table = Table(
        show_header=True,
        header_style="bold dark_orange",
        box=box.ASCII_DOUBLE_HEAD,
        title="乙二醇水溶液查询结果",
        title_style="bold green",
    )
    for _ in range(2):
        table.add_column("属性", justify="left", style="cyan", no_wrap=True)
        table.add_column("数值", justify="right", style="green", no_wrap=True)

    units = _result_units(unit)

    def _label(key: str) -> Text:
        label = Text(_DISPLAY[key][0], style="cyan")
        if key not in _NO_UNIT_KEYS and units[key]:
            label.append(f" {units[key]}", style="magenta")
        return label

    for left, right in _SINGLE_ROWS:
        table.add_row(
            _label(left),
            _fmt(result[left], _SINGLE_FORMATS[left]),
            _label(right),
            _fmt(result[right], _SINGLE_FORMATS[right]),
        )

    console.print(table)
    _print_note(
        (
            "比焓/比熵 = 25 °C 非零基准 h0/s0 + 显热积分，25 °C 处不为 0；",
            "同浓度下取差值计算吸放热与熵变。",
        )
    )


def print_multi_temp_table(results: list[dict[str, Any]], query_type: str, unit: str) -> None:
    """多温度查询结果 — 单张 7 列 rich 表格 + 固定属性脚注。

    脚注展示的是与输入口径相对的换算口径：用户按体积浓度查询时，
    脚注列出换算后的质量浓度（mass×100）；按质量浓度查询时列出
    换算后的体积浓度（volume×100）。标签与数值始终对应，请勿互换。
    """
    from rich import box
    from rich.table import Table
    from rich.text import Text

    normalized = normalize_query_type(query_type)
    conc_label = "质量浓度" if normalized == "volume" else "体积浓度"
    conc_value = results[0]["mass" if normalized == "volume" else "volume"] * 100
    freezing = results[0]["freezing_point"]
    boiling = results[0]["boiling_point"]

    table = Table(
        show_header=True,
        box=box.SIMPLE_HEAVY,
        title="乙二醇水溶液多温度查询结果",
        title_style="bold green",
        pad_edge=False,
        padding=(0, 1),
        collapse_padding=True,
    )
    temp_unit = _TEMP_UNIT_SUFFIX[unit]
    temp_header = Text("温度\n", style="bold dark_orange")
    temp_header.append(temp_unit, style="magenta")
    table.add_column(temp_header, justify="right", no_wrap=True)
    for prop, _spec in _MULTI_COLS:
        label, property_unit = _DISPLAY[prop]
        header = Text(f"{label}\n", style="bold dark_orange")
        header.append(property_unit, style="magenta")
        table.add_column(header, justify="right", no_wrap=True)

    for res in results:
        row = [_fmt(res["temperature"], ".2f")]
        for prop, spec in _MULTI_COLS:
            row.append(_fmt(res[prop], spec))
        table.add_row(*row)

    console.print(table)
    console.print()
    _print_kv("换算浓度", f"{conc_label} {conc_value:.2f} %")
    _print_kv("冰点 / 沸点", f"{_fmt(freezing, '.2f')} / {_fmt(boiling, '.2f')} {temp_unit}")
    _print_note(("焓/熵基准同单温度查询：25 °C 处为非零 h0/s0，同浓度下取差值有效。",))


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


def _help_formatter(*, rich_help: bool) -> type[argparse.HelpFormatter]:
    """按模式返回帮助格式器：交互/帮助路径用 74 列 rich 中文版式，其余用标准库。"""
    if not rich_help:
        return argparse.RawDescriptionHelpFormatter
    from rich_argparse import RawDescriptionRichHelpFormatter

    class _EgaspRichHelpFormatter(RawDescriptionRichHelpFormatter):
        @staticmethod
        def group_name_formatter(name: str) -> str:
            return "用法" if name.lower() == "usage" else name

        def __init__(
            self,
            prog: str,
            indent_increment: int = 2,
            max_help_position: int = 28,
            width: int | None = _LAYOUT_WIDTH,
            **kwargs: Any,
        ) -> None:
            super().__init__(
                prog,
                indent_increment=indent_increment,
                max_help_position=max_help_position,
                width=width,
                **kwargs,
            )

    return _EgaspRichHelpFormatter


def build_parser(*, rich_help: bool = True, json_errors: bool = False) -> argparse.ArgumentParser:
    """构造参数解析器；``rich_help=False`` 用标准库帮助格式（不导入 rich）。"""
    parser = _ArgumentParser(
        prog="egasp",
        add_help=False,
        description=(
            "乙二醇水溶液物性查询 · TP5 数据集（体积/质量浓度 0~1，温度 -50~125 °C）\n"
            "子命令 starccm / ccm：导出 STAR-CCM+ Table(T) 物性表\n"
            "（互为别名，详见 egasp starccm -h）"
        ),
        formatter_class=_help_formatter(rich_help=rich_help),
        json_errors=json_errors,
        epilog=(
            "示例:\n"
            "  egasp 25                          # 体积浓度 50%，25 °C\n"
            "  egasp -qt mass -qv 0.3 10 20 30   # 质量浓度 30%，多温度查询\n"
            "  egasp -u K --format json 298.15   # 开尔文输入，JSON 输出\n"
            "  egasp starccm 0.5                 # 导出 egw50.csv 并显示 STAR-CCM+ 设置\n"
            "\n"
            "退出码: 0 成功 · 1 输入/范围错误 · 2 用法错误 · 3 内部错误 · 130 中断\n"
            "JSON 契约: schema_version=2；失败时 stderr 输出\n"
            '  {"error":{"code","message"}}'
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
        help="温度单位：C 摄氏度（默认）/ K 开尔文，大小写不敏感",
    )
    g_input.add_argument(
        "query_temp",
        nargs="*",
        type=_temp_value,
        metavar="TEMP",
        help="查询温度，可传多个；省略默认 25 °C（K 模式 298.15 K）",
    )

    g_output.add_argument(
        "--format",
        choices=["table", "json"],
        default="table",
        help="输出格式：table 终端表格（默认）/ json 结构化数据",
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
    g_other.add_argument("-h", "--help", action="help", help="显示本帮助并退出")
    return parser


def build_starccm_parser(*, rich_help: bool = True, command: str = STARCCM_SUBCOMMAND) -> argparse.ArgumentParser:
    """构造 ``egasp starccm`` / ``egasp ccm`` 子命令解析器。"""
    parser = _ArgumentParser(
        prog=f"egasp {command}",
        add_help=False,
        description=(
            "导出 Simcenter STAR-CCM+ 的 Table(T) 物性表 CSV（K，rho / cp / k / mu）\n"
            "温度网格：valid_range 上步长 ≤ 0.25 K 的均匀笛卡尔网格\n"
            "（含两端点），支持 Cubic Interpolation"
        ),
        formatter_class=_help_formatter(rich_help=rich_help),
        epilog=(
            "STAR-CCM+ 设置:\n"
            "  1. Tools > Tables > New Table > File Table 导入 CSV\n"
            "  2. Material Properties 的 Method 选 Table(T)，Input Table 选该表\n"
            "  3. Table: Temperature 选 T_K；Table: Data 分别选 rho / cp / k / mu\n"
            "  4. 勾选 Cubic Interpolation\n"
            "  5. 仿真后检查全场温度是否在表温区内（表外温度会被钳位到端点值）\n"
            "\n"
            "示例:\n"
            f"  egasp {command} 0.5                 # 写入 egw50.csv（百分比随参数变化）\n"
            f"  egasp {command} 0.4 -o egw40.csv    # 显式指定输出文件\n"
        ),
    )

    g_input = parser.add_argument_group("输入参数")
    g_output = parser.add_argument_group("输出选项")

    g_input.add_argument(
        "volume_fraction",
        nargs="?",
        default=0.5,
        type=_conc_value,
        metavar="VOLUME_FRACTION",
        help="体积分数（0~1 小数，0.5 即 50 vol%%）；默认 0.5，TP5 数据集",
    )
    g_output.add_argument(
        "-o",
        "--output",
        default=None,
        metavar="CSV",
        help="输出 CSV 路径；省略时写入当前目录 egw<体积百分比>.csv（如 egw50.csv）",
    )
    g_output.add_argument(
        "--verbose",
        "-vb",
        action="store_true",
        help="将 DEBUG 及以上级别的日志输出到标准错误",
    )
    g_output.add_argument("-h", "--help", action="help", help="显示本帮助并退出")
    return parser


def _print_starccm_tutorial(info: Any) -> None:
    """导出成功后打印 STAR-CCM+ 设置教程。"""
    from rich.text import Text

    filename = info.path.name
    table_name = info.path.stem.upper().replace(".", "p").replace("-", "_")
    console.print()
    _print_rule()
    console.print("STAR-CCM+ 设置", style="bold green", justify="center")
    _print_rule()
    rows: tuple[tuple[str, str | None], ...] = (
        ("  1. Tools > Tables > New Table > File Table，选择刚导出的", None),
        (f"     {filename}（表名建议 {table_name}，无空格和特殊字符）", "dim"),
        ("  2. Physics > Material Properties，四项 Method 选 Table(T)", None),
        ("     Input Table 均选刚导入的表，Table: Temperature 均选 T_K：", None),
        ("       Density               -> Table: Data = rho", "green"),
        ("       Specific Heat         -> Table: Data = cp", "green"),
        ("       Thermal Conductivity  -> Table: Data = k", "green"),
        ("       Dynamic Viscosity     -> Table: Data = mu", "green"),
        ("  3. 勾选 Cubic Interpolation（本表为等距笛卡尔表，支持三次插值）", None),
        ("  4. 运行后检查全场温度是否在表温区内；表外温度会被钳位到端点值", None),
        ("", None),
        ("  注 : 仅单相液态，参考压力 101.325 kPa；不含压力维度、相变与表面张力。", "dim"),
    )
    for text, style in rows:
        console.print(Text(text, style=style) if style else Text(text))


def starccm_main(argv: list[str], *, command: str = STARCCM_SUBCOMMAND) -> int:
    """``egasp starccm`` / ``egasp ccm`` 子命令入口。"""
    global _verbose
    from egasp._starccm import default_starccm_filename, write_starccm_table

    want_help = any(arg in ("-h", "--help") for arg in argv)
    parser = build_starccm_parser(rich_help=want_help, command=command)
    args = parser.parse_args(argv)
    _verbose = bool(args.verbose)
    if args.verbose:
        from egasp.logger_config import setup_logger

        setup_logger(True)
    output = args.output if args.output is not None else default_starccm_filename(args.volume_fraction)
    try:
        info = write_starccm_table(args.volume_fraction, output)
    except EGASPError as exc:
        _print_error(str(exc))
        return EXIT_USER_ERROR
    except KeyboardInterrupt:
        _print_interrupted()
        return EXIT_INTERRUPTED
    except Exception:
        if _verbose:
            _logger().exception("内部错误:")
        _print_error("内部错误：详情见日志（加 -vb 可查看调试输出）")
        return EXIT_INTERNAL_ERROR

    _print_title("egasp · STAR-CCM+ 物性表导出")
    _print_kv("体积分数", f"{info.volume_fraction * 100:.2f} vol%（质量分数 {info.mass_fraction:.4f}）")
    _print_kv(
        "温度范围",
        f"{info.temperature_min_k:.4f} – {info.temperature_max_k:.4f} K"
        f"（{info.temperature_min_k - 273.15:.2f} – {info.temperature_max_k - 273.15:.2f} °C）",
    )
    _print_kv("温度网格", f"均匀笛卡尔 · 步长 {info.step_k:.6f} K · {info.row_count} 行")
    _print_kv("输出列", ", ".join(info.columns))
    _print_kv("输出文件", str(info.path), wrap=False)
    _print_success("已导出 STAR-CCM+ Table(T) 物性表")
    _print_starccm_tutorial(info)
    return 0


def _query_summary(
    results: list[dict[str, Any]],
    query_type: str,
    query_value: float,
    temps: list[float],
    unit: str,
) -> None:
    """打印查询头部信息（类型 / 浓度 / 温度三个 KV 行）。"""
    normalized = normalize_query_type(query_type)
    type_label = "体积浓度" if normalized == "volume" else "质量浓度"
    _print_kv("查询类型", f"{normalized}（{type_label}）")
    other_key = "mass" if normalized == "volume" else "volume"
    input_label = "体积分数" if normalized == "volume" else "质量分数"
    other_label = "质量分数" if normalized == "volume" else "体积分数"
    _print_kv(
        "查询浓度",
        f"{query_value:.4f} {input_label} · {other_label} {results[0][other_key]:.4f}",
    )
    temp_text = " / ".join(f"{temp:.2f}" for temp in temps) + f" {_TEMP_UNIT_SUFFIX[unit]}"
    _print_kv("查询温度", temp_text)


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

    _print_title("egasp · 乙二醇水溶液物性查询")
    _query_summary(results, args.query_type, args.query_value, temps, unit)
    console.print()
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
    from rich.text import Text

    if not sys.stdin.isatty():
        raise InvalidInputError("非交互环境不支持无参数交互模式；请传入查询参数（见 egasp -h）")

    _print_title("egasp · 交互式物性查询")
    try:
        unit = _ask_unit()
        console.print(Text(f"  [√] 温度单位   : {unit}（{_TEMP_UNIT_SUFFIX[unit]}）", style="bold green"))
        count = 0
        while True:
            query_type = _ask_query_type()
            type_label = "体积浓度" if query_type == "volume" else "质量浓度"
            console.print(Text(f"  [√] 浓度类型   : {query_type}（{type_label}）", style="bold green"))
            query_value = _ask_concentration()
            console.print(Text(f"  [√] 查询浓度   : {query_value:.4f}（小数分数）", style="bold green"))
            query_temp = _ask_temperature(unit)
            console.print(Text(f"  [√] 查询温度   : {query_temp:.2f} {_TEMP_UNIT_SUFFIX[unit]}", style="bold green"))
            console.print()

            mix = Mixture(
                query_value,
                fraction_type=query_type,
                dataset="tp5",
                temperature_unit=unit,
            )
            result = _query_one(mix, query_temp)
            count += 1
            _print_title("egasp · 乙二醇水溶液物性查询")
            normalized = normalize_query_type(query_type)
            other_key = "mass" if normalized == "volume" else "volume"
            input_label = "体积分数" if normalized == "volume" else "质量分数"
            other_label = "质量分数" if normalized == "volume" else "体积分数"
            _print_kv("查询类型", f"{normalized}（{type_label}）")
            _print_kv(
                "查询浓度",
                f"{query_value:.4f} {input_label} · {other_label} {result[other_key]:.4f}",
            )
            _print_kv("查询温度", f"{query_temp:.2f} {_TEMP_UNIT_SUFFIX[unit]}")
            console.print()
            print_single_table(result, unit)

            again = Prompt.ask("[bold green]是否继续查询？[/] [dim](y/N)[/]", default="n").strip().lower()
            if again not in ("y", "yes"):
                break
            console.print()

        console.print()
        _print_rule()
        console.print(f"查询结束 · 本次查询 {count} 组", style="bold green", justify="center")
        _print_rule()
        return 0
    except KeyboardInterrupt:
        error_console.input("\n[yellow]已中断，按回车退出...[/]")
        return EXIT_INTERRUPTED
    except Exception:
        if _verbose:
            _logger().exception("程序发生异常:")
        error_console.input("[red]程序运行出错，按回车退出...[/red]")
        return EXIT_INTERNAL_ERROR


# ---------------------------------------------------------------------------
# 分发入口
# ---------------------------------------------------------------------------


def _error_hint(exc: EGASPError) -> str:
    """为非 JSON 模式下的用户错误提供简短处理提示。"""
    if "温度" in str(exc):
        return "温度范围 -50~125 °C（K 模式 223.15~398.15 K），详见 egasp -h"
    return "请检查输入取值是否在有效范围内，详见 egasp -h"


def main(argv: list[str] | None = None) -> int:
    """按是否提供参数分发查询。"""
    global _verbose
    raw = sys.argv[1:] if argv is None else argv
    if raw and raw[0] in STARCCM_SUBCOMMANDS:
        return starccm_main(raw[1:], command=raw[0])

    want_help = any(arg in ("-h", "--help") for arg in raw)
    json_requested = _json_requested(raw)
    parser = build_parser(rich_help=want_help, json_errors=json_requested)
    args = parser.parse_args(raw)
    _verbose = bool(args.verbose)
    json_mode = args.format == "json" and bool(raw)

    if args.verbose:
        from egasp.logger_config import setup_logger

        setup_logger(True)

    def _emit_error(code: str, message: str, *, hint: str | None = None) -> None:
        if json_mode:
            print(json.dumps({"error": {"code": code, "message": message}}, ensure_ascii=False), file=sys.stderr)
        else:
            _print_error(message, hint=hint)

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
        _emit_error(exc.code, str(exc), hint=None if json_mode else _error_hint(exc))
        return EXIT_USER_ERROR
    except KeyboardInterrupt:
        if json_mode:
            _emit_error("interrupted", "已中断")
        else:
            _print_interrupted()
        return EXIT_INTERRUPTED
    except Exception:
        if _verbose:
            _logger().exception("内部错误:")
        _emit_error("internal_error", "内部错误：详情见日志（加 -vb 可查看调试输出）")
        return EXIT_INTERNAL_ERROR


if __name__ == "__main__":
    sys.exit(main())
