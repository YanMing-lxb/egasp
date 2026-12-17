"""命令行入口，支持交互式和非交互式查询。"""

from __future__ import annotations

import argparse
import json
import logging
import math
import sys
from typing import Any

from rich import box
from rich.console import Console
from rich.prompt import Prompt
from rich.table import Table
from rich_argparse import RawDescriptionRichHelpFormatter

from egasp.core import EGASP
from egasp.exceptions import EGASPError, InvalidInputError, PropertyOutOfRangeError
from egasp.logger_config import setup_logger
from egasp.validate import (
    TEMP_MAX,
    TEMP_MIN,
    normalize_query_type,
    normalize_temp_unit,
    validate_concentration,
    validate_temperature,
)
from egasp.version import __project_name__, __version__

logger = logging.getLogger("egasp")
console = Console()  # 结果展示（stdout）
error_console = Console(stderr=True)  # 错误与诊断（stderr），避免污染 JSON/管道输出

# ---------------------------------------------------------------------------
# 展示层常量：属性中文标签 + 单位（CLI / 表格 / JSON 共用）
# ---------------------------------------------------------------------------

_DISPLAY: dict[str, tuple[str, str]] = {
    "mass": ("质量浓度", "fraction"),
    "volume": ("体积浓度", "fraction"),
    "freezing": ("冰点", "°C"),
    "boiling": ("沸点", "°C"),
    "rho": ("密度", "kg/m³"),
    "cp": ("比热容", "J/kg·K"),
    "h": ("焓值", "J/kg"),
    "s": ("熵值", "J/kg·K"),
    "k": ("导热系数", "W/m·K"),
    "mu": ("动力粘度", "Pa·s"),
}

# 单温度表左右两栏的属性顺序
_SINGLE_ROWS: list[tuple[str, str]] = [
    ("mass", "rho"),
    ("volume", "cp"),
    ("freezing", "k"),
    ("boiling", "mu"),
    ("h", "s"),
]

# 单温度表按物性选择展示精度，避免 k、质量/体积分数被统一 .2f 截断
_SINGLE_FORMATS: dict[str, str] = {
    "mass": ".4f",
    "volume": ".4f",
    "freezing": ".2f",
    "boiling": ".2f",
    "rho": ".2f",
    "cp": ".2f",
    "k": ".4f",
    "mu": ".4e",
    "h": ".2f",
    "s": ".2f",
}

# 保留足够小数位以消除浮点尾差，同时维持黏度等小量级字段的有效数字
_JSON_DECIMALS = 12

# 多温度表展示的属性与数值格式
_MULTI_COLS: list[tuple[str, str]] = [
    ("rho", ".2f"),
    ("cp", ".2f"),
    ("k", ".4f"),
    ("mu", ".4e"),
    ("h", ".2f"),
    ("s", ".2f"),
]

_TEMP_UNIT_SUFFIX = {"C": "°C", "K": "K"}


def _fmt(value: float | None, format_str: str) -> str:
    """None/NaN/Inf 统一显示为 N/A，否则按格式串渲染。"""
    if value is None or not math.isfinite(value):
        return "N/A"
    return f"{value:{format_str}}"


# ---------------------------------------------------------------------------
# argparse 类型校验器
# ---------------------------------------------------------------------------


def _conc_value(text: str) -> float:
    """解析浓度；TP5 浓度范围 0–1（小数分数）。"""
    try:
        value = float(text)
        validate_concentration(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"浓度必须是数字，得到 {text!r}") from exc
    except EGASPError as exc:
        raise argparse.ArgumentTypeError(f"浓度 {text!r} 非法：{exc!s}") from exc
    return value


def _temp_value(text: str) -> float:
    """解析温度数值；范围校验在确定单位后统一进行（支持 K 输入）。"""
    try:
        return float(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"温度必须是数字，得到 {text!r}") from exc


def _validate_temps(temps: list[float], unit: str) -> None:
    """按温度单位把输入折算回 °C 后做有效域检查。"""
    offset = 273.15 if unit == "K" else 0.0
    for temp in temps:
        validate_temperature(temp - offset)


# ---------------------------------------------------------------------------
# 表格输出
# ---------------------------------------------------------------------------


def _result_units(unit: str) -> dict[str, str]:
    """生成属性 → 单位映射；温度类属性随单位切换。"""
    units: dict[str, str] = {}
    for key, (_label, u) in _DISPLAY.items():
        if key in ("freezing", "boiling"):
            units[key] = _TEMP_UNIT_SUFFIX[unit]
        else:
            units[key] = u
    return units


def print_single_table(result: dict[str, Any], unit: str) -> None:
    """单温度查询结果 — 双栏 rich 表格。"""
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
        left_label, left_unit = _DISPLAY[left]
        left_value = _fmt(result[left], _SINGLE_FORMATS[left])
        if right:
            right_label, right_unit = _DISPLAY[right]
            right_value = _fmt(result[right], _SINGLE_FORMATS[right])
            table.add_row(
                left_label,
                units[left] if left in ("freezing", "boiling") else left_unit,
                left_value,
                right_label,
                units[right] if right in ("freezing", "boiling") else right_unit,
                right_value,
            )
        else:
            table.add_row(left_label, left_unit, left_value, "", "", "")

    console.print(table)
    console.print("[dim]注：焓值与熵值为相对参考值（25 °C 基准），同一浓度下可取焓差/熵差计算吸放热与熵变。[/dim]")


def print_multi_temp_table(results: list[dict[str, Any]], query_type: str, unit: str) -> None:
    """多温度查询结果 — 单张 rich 表格 + 固定属性脚注。

    脚注展示的是与输入口径相对的换算口径：用户按体积浓度查询时，
    脚注列出换算后的质量浓度（mass×100）；按质量浓度查询时列出
    换算后的体积浓度（volume×100）。标签与数值始终对应，请勿互换。
    """
    normalized = normalize_query_type(query_type)
    conc_label = "质量浓度" if normalized == "volume" else "体积浓度"
    conc_value = results[0]["mass"] * 100 if normalized == "volume" else results[0]["volume"] * 100
    freezing = results[0]["freezing"]
    boiling = results[0]["boiling"]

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
        row = [_fmt(res["temp"], ".2f")]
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
    """消除浮点尾差；保留 12 位小数以兼顾小量级物性精度，非有限值转为 null。"""
    if value is None:
        return None
    number = float(value)
    return round(number, _JSON_DECIMALS) if math.isfinite(number) else None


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
    records = []
    for res in results:
        records.append(
            {
                "mass": _clean(res["mass"]),
                "volume": _clean(res["volume"]),
                "freezing": _clean(res["freezing"]),
                "boiling": _clean(res["boiling"]),
                "rho": _clean(res["rho"]),
                "cp": _clean(res["cp"]),
                "h": _clean(res["h"]),
                "k": _clean(res["k"]),
                "mu": _clean(res["mu"]),
                "s": _clean(res["s"]),
            }
        )
    return {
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


def _query_one(eg: EGASP, temp: float, query_type: str, conc: float, unit: str) -> dict[str, Any]:
    """单次查询并组装结果字典。"""
    logger.debug("物性查询，浓度类型=%s，浓度分数=%g，温度=%g %s", query_type, conc, temp, unit)
    mass, volume, freezing, boiling, rho, cp, k, mu, h, s = eg.props(temp, query_type, conc, temp_unit=unit)
    return {
        "temp": temp,
        "mass": mass,
        "volume": volume,
        "freezing": freezing,
        "boiling": boiling,
        "rho": rho,
        "cp": cp,
        "k": k,
        "mu": mu,
        "h": h,
        "s": s,
    }


# ---------------------------------------------------------------------------
# 非交互 CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="egasp",
        description=(
            "[i]乙二醇水溶液物性查询：密度/比热容/焓/熵/导热系数/动力粘度，附冰点、沸点。[/]\n"
            "[i]体积/质量浓度 0~1，温度 -50~125°C；默认数据源 EGW-TP5，可选 SR-1。[/]"
        ),
        formatter_class=RawDescriptionRichHelpFormatter,
        epilog=(
            "示例:\n"
            "  egasp                            # 无参数，进入交互查询\n"
            "  egasp 25                         # 体积浓度 50%，25°C\n"
            "  egasp -d sr1 25                  # 使用 SR-1 数据源\n"
            "  egasp -qt mass -qv 0.3 10 20 30  # 质量浓度 30%，多温度查询\n"
            "  egasp -u K --format json 298.15  # 开尔文输入，JSON 输出\n"
            "  egasp -vb 25                     # 查询并输出 DEBUG 日志"
        ),
    )

    g_input = parser.add_argument_group("输入参数")
    g_output = parser.add_argument_group("输出选项")
    g_other = parser.add_argument_group("其他")

    g_input.add_argument(
        "-d",
        "--dataset",
        choices=["tp5", "sr1"],
        default="tp5",
        help="数据源：tp5 = EGW-TP5（默认）/ sr1 = EGW-SR1",
    )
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
        help="查询温度，可传多个；单温度出双栏表，多温度出多温度表（°C -50~125，K 模式 223.15~398.15）",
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


def cli_main(args: argparse.Namespace, eg: EGASP) -> int:
    unit = normalize_temp_unit(args.unit)
    if not args.query_temp:
        raise InvalidInputError("请提供至少一个查询温度（见 egasp -h）")

    _validate_temps(args.query_temp, unit)
    results = [_query_one(eg, temp, args.query_type, args.query_value, unit) for temp in args.query_temp]

    if args.format == "json":
        payload = _build_payload(results, args.query_type, args.query_value, args.query_temp, unit, eg.dataset)
        print(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False))
        return 0

    banner_console = Console(width=59)
    banner_console.print(f"\n[bold green]{__project_name__}[/bold green]", justify="center")
    banner_console.print("-----+--------------------------------------------+-----")
    banner_console.print(f"查询类型: {normalize_query_type(args.query_type)}")
    banner_console.print(f"数据源: {eg.dataset}")
    banner_console.print(f"查询浓度: {args.query_value}（小数分数）")
    banner_console.print(f"查询温度: {args.query_temp} {_TEMP_UNIT_SUFFIX[unit]}")
    banner_console.print("-----+--------------------------------------------+-----")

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


def _ask_concentration() -> float:
    while True:
        raw = Prompt.ask("[bold]2. 输入浓度 [dim](小数分数，0.5 即 50%)[/]", default="0.5")
        try:
            return validate_concentration(float(raw))
        except ValueError:
            console.print("[red]浓度必须是数字，请重新输入[/red]")
        except InvalidInputError as exc:
            console.print(f"[red]{exc!s}，请重新输入[/red]")
        except PropertyOutOfRangeError as exc:
            console.print(f"[red]{exc!s}，请重新输入[/red]")


def _ask_temperature(unit: str) -> float:
    lo, hi = (TEMP_MIN, TEMP_MAX) if unit == "C" else (TEMP_MIN + 273.15, TEMP_MAX + 273.15)
    while True:
        raw = Prompt.ask(f"[bold]3. 输入温度 [dim]({lo:g}~{hi:g} {_TEMP_UNIT_SUFFIX[unit]})[/]")
        try:
            temp = float(raw)
            validate_temperature(temp - (273.15 if unit == "K" else 0.0))
            return temp
        except ValueError:
            console.print("[red]温度必须是数字，请重新输入[/red]")
        except InvalidInputError as exc:
            console.print(f"[red]{exc!s}，请重新输入[/red]")
        except PropertyOutOfRangeError as exc:
            console.print(f"[red]{exc!s}，请重新输入[/red]")


def input_main(eg: EGASP) -> int:
    input_console = Console(width=59)
    input_console.print(f"\n[bold green]{__project_name__}[/bold green]", justify="center")
    input_console.print("-----+--------------------------------------------+-----")

    unit = "C"
    try:
        while True:
            query_type = _ask_query_type()
            input_console.print(f"[green]✓ 已选择类型: {query_type}[/]")
            query_value = _ask_concentration()
            input_console.print(f"[green]✓ 浓度已确认: {query_value}[/]")
            query_temp = _ask_temperature(unit)
            input_console.print(f"[green]✓ 温度已确认: {query_temp}{_TEMP_UNIT_SUFFIX[unit]}[/]\n")

            result = _query_one(eg, query_temp, query_type, query_value, unit)
            input_console.print("-----+--------------------------------------------+-----\n")
            print_single_table(result, unit)

            again = Prompt.ask("[green]是否继续查询？[dim](y/N)[/]", default="n").strip().lower()
            if again not in ("y", "yes"):
                break
            input_console.print()

        return 0
    except KeyboardInterrupt:
        error_console.input("\n[yellow]已中断，按回车退出...[/]")
        return 130
    except Exception:
        logger.exception("程序发生异常:")
        error_console.input("[red]程序运行出错，按回车退出...[/red]")
        return 2


# ---------------------------------------------------------------------------
# 分发入口
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    """按是否提供参数分发查询。"""
    raw = sys.argv[1:] if argv is None else argv

    parser = build_parser()
    args = parser.parse_args(raw)
    eg = EGASP(dataset=args.dataset)

    setup_logger(args.verbose)

    try:
        if not raw:
            return input_main(eg)
        return cli_main(args, eg)
    except EGASPError as exc:
        error_console.print(f"[red]错误:[/red] {exc!s}")
        return 1
    except KeyboardInterrupt:
        error_console.print("\n[yellow]已中断[/yellow]")
        return 130
    except Exception:
        logger.exception("内部错误:")
        error_console.print("[red]内部错误：详情见日志（加 -vb 可查看调试输出）[/red]")
        return 2


if __name__ == "__main__":
    sys.exit(main())
