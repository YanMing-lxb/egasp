# /// script
# requires-python = ">=3.15"
# dependencies = ["pywin32>=305; sys_platform == 'win32'"]
# ///
"""在受控 Excel 环境生成表格桥接原型。"""

import argparse
import runpy
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

from pywintypes import com_error
from win32com.client import DispatchEx

ROOT = Path(__file__).resolve().parents[2]
ADDIN_SOURCE = ROOT / "excel_addin/prototype"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
TYPES_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
RIBBON_PART = "customUI/customUI14.xml"
CORE_NS = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
OPEN_EVENT = """Option Explicit

Private Sub Workbook_Open()
    ' Ask the host to resolve the macro before it binds worksheet formulas.
    On Error Resume Next
    Application.Run "EG_INITIALIZE"
End Sub
"""


def add_ribbon(output: Path, version: str) -> None:
    temp = output.with_suffix(".zip")
    try:
        with ZipFile(output) as source, ZipFile(temp, "w") as destination:
            for item in source.infolist():
                data = source.read(item)
                if item.filename == "_rels/.rels":
                    root = ET.fromstring(data)
                    ET.SubElement(root, f"{{{REL_NS}}}Relationship", {
                        "Id": "rIdEGASPRibbon",
                        "Type": "http://schemas.microsoft.com/office/2007/relationships/ui/extensibility",
                        "Target": RIBBON_PART,
                    })
                    data = ET.tostring(root, encoding="UTF-8", xml_declaration=True)
                elif item.filename == "[Content_Types].xml":
                    root = ET.fromstring(data)
                    ET.SubElement(
                        root, f"{{{TYPES_NS}}}Override",
                        PartName=f"/{RIBBON_PART}", ContentType="application/xml",
                    )
                    data = ET.tostring(root, encoding="UTF-8", xml_declaration=True)
                elif item.filename == "docProps/core.xml":
                    root = ET.fromstring(data)
                    version_node = root.find(f"{{{CORE_NS}}}version")
                    if version_node is None:
                        version_node = ET.SubElement(root, f"{{{CORE_NS}}}version")
                    version_node.text = version
                    data = ET.tostring(root, encoding="UTF-8", xml_declaration=True)
                destination.writestr(item, data)
            destination.write(ADDIN_SOURCE / "customUI.xml", RIBBON_PART)
        temp.replace(output)
    finally:
        temp.unlink(missing_ok=True)


def build_xlam(output: Path) -> None:
    version = runpy.run_path(str(ROOT / "src/egasp/version.py"))["__version__"]
    excel = DispatchEx("Excel.Application")
    try:
        excel.DisplayAlerts = False
        workbook = excel.Workbooks.Add()
        try:
            component = workbook.VBProject.VBComponents.Add(1)
            component.Name = "EGASP_Prototype"
            source = ADDIN_SOURCE / "EGASP_Prototype.bas"
            code = source.read_text(encoding="ascii").replace(
                "Option Explicit\n", f'Option Explicit\nPrivate Const EGASP_BUILD_VERSION As String = "{version}"\n', 1,
            )
            component.CodeModule.AddFromString(code)
            document = workbook.VBProject.VBComponents.Item(workbook.CodeName)
            document.CodeModule.AddFromString(OPEN_EVENT)
            workbook.IsAddin = True
            workbook.SaveAs(str(output), FileFormat=55)
        finally:
            workbook.Close(False)
    finally:
        excel.Quit()

    add_ribbon(output, version)
    with ZipFile(output) as package:
        if package.getinfo("xl/vbaProject.bin").file_size == 0:
            raise ValueError("加载项的 VBA 项目为空")
        ET.fromstring(package.read(RIBBON_PART))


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
