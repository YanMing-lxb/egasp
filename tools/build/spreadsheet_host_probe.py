# /// script
# requires-python = ">=3.15"
# dependencies = ["pywin32>=305; sys_platform == 'win32'"]
# ///
"""在 Excel 和 WPS 中检查原型公式、重算和工作簿互通。"""

import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from win32com.client import DispatchEx

HOSTS = {"excel": "Excel.Application", "wps": "ket.Application"}
EXPECTED_DENSITY = 1071.11
NUM_ERROR = -2146826252


def check_workbook(app, workbook, *, new: bool) -> dict:
    sheet = workbook.Worksheets.Item(1)
    if new:
        start = perf_counter()
        sheet.Range("A1").Formula = '=EG_RHO("volume",0.5,25)'
        sheet.Range("A1").Calculate()
        cold_ms = (perf_counter() - start) * 1000
    else:
        cold_ms = None
    sheet.Range("A1").Calculate()
    value = sheet.Range("A1").Value2
    if not isinstance(value, (int, float)) or abs(value - EXPECTED_DENSITY) > 1e-10:
        raise RuntimeError(f"样例计算失败，A1={value!r}")

    if new:
        sheet.Range("A2").Formula = '=EG_RHO("volume",0.5,999)'
        sheet.Range("B1:B1000").FormulaR1C1 = '=EG_RHO("volume",0.5,25+(ROW()-1)/100)'
    elapsed = []
    for _ in range(5):
        start = perf_counter()
        app.CalculateFull()
        elapsed.append((perf_counter() - start) * 1000)
    error = sheet.Range("A2").Value2
    if error != NUM_ERROR:
        raise RuntimeError(f"预期 A2 返回 #NUM!，实际为 {error!r}")
    results = sheet.Range("B1:B1000").Value2
    if len(results) != 1000 or any(not isinstance(row[0], (int, float)) or row[0] <= 0 for row in results):
        raise RuntimeError("性能工作表存在未计算的单元格")
    return {"version": app.Version, "cold_ms": cold_ms, "median_recalc_ms": median(elapsed)}


def probe(host: str, addin_path: Path, workbook_path: Path) -> dict:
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
