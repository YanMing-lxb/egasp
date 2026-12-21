"""在 Excel 和 WPS 中检查加载项公式、重算和工作簿互通。"""

import argparse
import json
import sys
from pathlib import Path
from statistics import median
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from egasp._golden import (  # noqa: E402
    GOLDEN_VALUES,
    REFERENCE_BOILING_K,
    REFERENCE_FREEZING_C,
    REFERENCE_MASS_FRACTION,
    REFERENCE_VOLUME_FRACTION,
)

HOSTS = {"excel": "Excel.Application", "wps": "ket.Application"}
NUM_ERROR = -2146826252
NA_ERROR = -2146826246
VALUE_ERROR = -2146826273


def build_formulas(golden: dict[str, float] = GOLDEN_VALUES) -> tuple[tuple[str, float], ...]:
    """按唯一金值表构建探针公式清单。"""
    return (
        ('=EGASP("CP","v",0.5,25)', golden["cp"]),
        ('=EGASP("enthalpy",,0.5,25)', golden["h"]),
        ('=EGASP("s","vf",0.5,25)', golden["s"]),
        ('=EGASP("entropy","vf",0.5,25)', golden["s"]),
        ('=EGASP("k","volume",0.5,25)', golden["k"]),
        ('=EGASP("mu","vf",0.5,25)', golden["mu"]),
        ('=EGASP("tf","vf",0.5)', REFERENCE_FREEZING_C),
        ('=EGASP("tb","vf",0.5,,"K")', REFERENCE_BOILING_K),
        ('=EGASP("mf","vf",0.5)', REFERENCE_MASS_FRACTION),
        (f'=EGASP("phi","MF",{REFERENCE_MASS_FRACTION!r})', REFERENCE_VOLUME_FRACTION),
        ('=EGASP("density","vf",0.5,298.15,"K")', golden["rho"]),
        ('=EGASP("rho",F1,F2,F3)', golden["rho"]),
        ('=EGASP("rho","vf",,25)', VALUE_ERROR),
        ('=EGASP("rho","vf",0.5)', golden["rho"]),
        ('=EGASP("rho","",0.5,25)', golden["rho"]),
        ('=EGASP("rho","vf",0.5,"abc")', VALUE_ERROR),
        ('=EGASP("rho","vf","abc",25)', VALUE_ERROR),
        ('=EGASP("rho","vf",0.5,25,"celsius")', VALUE_ERROR),
        ('=EGASP("unknown","vf",0.5,25)', VALUE_ERROR),
    )


FORMULAS = build_formulas()


def check_workbook(app, workbook, *, new: bool) -> dict:
    sheet = workbook.Worksheets.Item(1)
    if new:
        start = perf_counter()
        sheet.Range("A1").Formula = '=EGASP("rho","vf",0.5,25)'
        # WPS 的 Range.Calculate 会丢失 VBA 函数的外部加载项引用。
        app.CalculateFull()
        cold_ms = (perf_counter() - start) * 1000
    else:
        cold_ms = None
        app.CalculateFull()
    value = sheet.Range("A1").Value2
    if not isinstance(value, (int, float)) or abs(value - GOLDEN_VALUES["rho"]) > 1e-10:
        raise RuntimeError(f"样例计算失败，A1={value!r}")

    if new:
        sheet.Range("A2").Formula = '=EGASP("rho","vf",0.5,999)'
        sheet.Range("A3").Formula = '=EGASP("rho","vf",0,101)'
        sheet.Range("B1:B1000").FormulaR1C1 = '=EGASP("rho","vf",0.5,25+(ROW()-1)/100)'
        sheet.Range("F1:F3").Value2 = (("vf",), (0.5,), (25,))
        for index, (formula, _) in enumerate(FORMULAS, start=1):
            sheet.Range(f"C{index}").Formula = formula
    elapsed = []
    for _ in range(5):
        start = perf_counter()
        app.CalculateFull()
        elapsed.append((perf_counter() - start) * 1000)
    error = sheet.Range("A2").Value2
    if error != NUM_ERROR:
        raise RuntimeError(f"预期 A2 返回 #NUM!，实际为 {error!r}")
    phase_error = sheet.Range("A3").Value2
    if phase_error != NA_ERROR:
        raise RuntimeError(f"预期相态无效格 A3 返回 #N/A，实际为 {phase_error!r}")
    results = sheet.Range("B1:B1000").Value2
    if len(results) != 1000 or any(not isinstance(row[0], (int, float)) or row[0] <= 0 for row in results):
        raise RuntimeError("性能工作表存在未计算的单元格")
    for index, (formula, expected) in enumerate(FORMULAS, start=1):
        value = sheet.Range(f"C{index}").Value2
        if not isinstance(value, (int, float)) or abs(value - expected) > max(1e-12, abs(expected) * 1e-12):
            raise RuntimeError(f"{formula}：预期 {expected!r}，实际为 {value!r}")
    return {"version": app.Version, "cold_ms": cold_ms, "median_recalc_ms": median(elapsed)}


def probe(host: str, addin_path: Path, workbook_path: Path) -> dict:
    from win32com.client import DispatchEx

    app = DispatchEx(HOSTS[host])
    addin = workbook = None
    try:
        app.DisplayAlerts = False
        addin = app.Workbooks.Open(str(addin_path))
        existing = workbook_path.exists()
        workbook = app.Workbooks.Open(str(workbook_path)) if existing else app.Workbooks.Add()
        report = check_workbook(app, workbook, new=not existing)
        if existing:
            workbook.Save()
        else:
            workbook.SaveAs(str(workbook_path), FileFormat=51)
        return {"host": host, **report}
    finally:
        try:
            if workbook is not None:
                workbook.Close(False)
            if addin is not None:
                addin.Close(False)
        finally:
            app.Quit()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--addin", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.output.resolve()
    addin = args.addin.resolve(strict=True)
    root.mkdir(parents=True, exist_ok=False)

    routes = {
        "excel-wps-excel": ("excel", "wps", "excel"),
        "wps-excel-wps": ("wps", "excel", "wps"),
    }
    for route, hosts in routes.items():
        workbook = root / f"{route}.xlsx"
        for host in hosts:
            print(json.dumps({"route": route, **probe(host, addin, workbook)}), flush=True)


if __name__ == "__main__":
    main()
