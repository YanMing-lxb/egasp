# /// script
# requires-python = ">=3.15"
# dependencies = ["pywin32>=305; sys_platform == 'win32'"]
# ///
"""在受控 Excel 环境生成表格桥接原型。"""

import argparse
from pathlib import Path
from zipfile import ZipFile

from pywintypes import com_error
from win32com.client import DispatchEx

ROOT = Path(__file__).resolve().parents[2]


def build_xlam(output: Path) -> None:
    excel = DispatchEx("Excel.Application")
    try:
        excel.DisplayAlerts = False
        workbook = excel.Workbooks.Add()
        try:
            component = workbook.VBProject.VBComponents.Add(1)
            component.Name = "EGASP_Prototype"
            source = ROOT / "excel_addin/prototype/EGASP_Prototype.bas"
            component.CodeModule.AddFromString(source.read_text(encoding="ascii"))
            workbook.IsAddin = True
            workbook.SaveAs(str(output), FileFormat=55)
        finally:
            workbook.Close(False)
    finally:
        excel.Quit()

    with ZipFile(output) as package:
        if package.getinfo("xl/vbaProject.bin").file_size == 0:
            raise ValueError("加载项的 VBA 项目为空")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.name != "EGASP.xlam" or output.exists() or not output.parent.is_dir():
        parser.error("请在原型目录中指定尚不存在的 EGASP.xlam")
    try:
        build_xlam(output)
    except (com_error, OSError, ValueError) as exc:
        parser.exit(1, f"生成 EGASP.xlam 失败：{exc}\n")


if __name__ == "__main__":
    main()
