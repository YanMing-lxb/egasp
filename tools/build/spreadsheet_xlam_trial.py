# /// script
# requires-python = ">=3.15"
# dependencies = ["pyopenvba==6.6.0"]
# ///
"""从同一份 VBA 源码构建无 Office 的 XLAM 对照工件。"""

import argparse
import runpy
from pathlib import Path

from pyopenvba import ExcelFile
from spreadsheet_xlam import OPEN_EVENT, ROOT, add_ribbon, module_source


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output.resolve()
    if output.name != "EGASP.xlam" or output.exists() or not output.parent.is_dir():
        parser.error("在载荷目录中指定尚不存在的 EGASP.xlam")

    version = runpy.run_path(str(ROOT / "src/egasp/version.py"))["__version__"]
    with ExcelFile.create_new(output) as workbook:
        workbook.vba_project().rename_module("Module1", "EGASP_Native")
        workbook.set_module("EGASP_Native", module_source(version))
        workbook.set_module("ThisWorkbook", OPEN_EVENT)
        workbook.save()
    add_ribbon(output, version)
    with ExcelFile(output) as workbook:
        if "Workbook_Open" not in workbook.get_module("ThisWorkbook"):
            raise ValueError("工作簿启动事件没有写入加载项")
        if f'EGASP_BUILD_VERSION As String = "{version}"' not in workbook.get_module("EGASP_Native"):
            raise ValueError("加载项 VBA 版本不一致")


if __name__ == "__main__":
    main()
