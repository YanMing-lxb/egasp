"""从 VBA 源码生成 EGASP 表格加载项。"""

import argparse
import runpy
import shutil
import xml.etree.ElementTree as ET
from importlib.metadata import version as installed_version
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
ADDIN_SOURCE = ROOT / "addin"
HELP_SOURCE = ROOT / "docs/EGASP-Spreadsheet-Help.html"


def _step(message: str) -> None:
    print(f"==> {message}", flush=True)


def _ok(message: str) -> None:
    print(f"✓ {message}", flush=True)
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
TYPES_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
RIBBON_PART = "customUI/customUI14.xml"
DC_NS = "http://purl.org/dc/elements/1.1/"
DCTERMS_NS = "http://purl.org/dc/terms/"

HELPERS_MODULE = "EGASP_QueryHelpers"
FORM_NAME = "frmEGASPQuery"
FORM_WIDTH = 560
FORM_HEIGHT = 540

# (kind, name, container, left, top, width, height, caption-or-value)
FORM_CONTROLS = (
    ("Frame", "fraBanner", None, 0, 0, 560, 56, None),
    ("Label", "lblBrand", "fraBanner", 16, 6, 360, 22, "EGASP"),
    ("Label", "lblSubtitle", "fraBanner", 16, 30, 430, 16, ""),
    ("CommandButton", "btnLang", "fraBanner", 486, 12, 58, 24, "EN"),
    ("Frame", "fraGroup", None, 12, 60, 536, 152, None),
    ("Label", "lblGroupTitle", "fraGroup", 10, 5, 300, 16, ""),
    ("Label", "lblGroup", "fraGroup", 10, 26, 34, 16, ""),
    ("ComboBox", "cboGroup", "fraGroup", 46, 23, 194, 22, None),
    ("CommandButton", "btnSaveGroup", "fraGroup", 244, 23, 70, 22, ""),
    ("CommandButton", "btnDeleteGroup", "fraGroup", 318, 23, 58, 22, ""),
    ("CommandButton", "btnSelectAll", "fraGroup", 380, 23, 44, 22, ""),
    ("CommandButton", "btnReset", "fraGroup", 428, 23, 84, 22, ""),
    ("CheckBox", "chkProp0", "fraGroup", 16, 48, 160, 20, "rho"),
    ("CheckBox", "chkProp1", "fraGroup", 186, 48, 160, 20, "cp"),
    ("CheckBox", "chkProp2", "fraGroup", 356, 48, 160, 20, "h"),
    ("CheckBox", "chkProp3", "fraGroup", 16, 78, 160, 20, "k"),
    ("CheckBox", "chkProp4", "fraGroup", 186, 78, 160, 20, "mu"),
    ("CheckBox", "chkProp5", "fraGroup", 356, 78, 160, 20, "tf"),
    ("CheckBox", "chkProp6", "fraGroup", 16, 108, 160, 20, "tb"),
    ("CheckBox", "chkProp7", "fraGroup", 186, 108, 160, 20, "mf"),
    ("CheckBox", "chkProp8", "fraGroup", 356, 108, 160, 20, "vf"),
    ("Label", "lblGroupHint", "fraGroup", 10, 132, 516, 16, ""),
    ("Frame", "fraInput", None, 12, 218, 536, 146, None),
    ("Label", "lblInputTitle", "fraInput", 10, 5, 300, 16, ""),
    ("Label", "lblBasis", "fraInput", 10, 27, 58, 16, ""),
    ("ComboBox", "cboBasis", "fraInput", 72, 24, 66, 22, None),
    ("CheckBox", "chkCellBasis", "fraInput", 144, 24, 96, 22, ""),
    ("TextBox", "txtBasis", "fraInput", 72, 46, 390, 22, ""),
    ("CommandButton", "btnPickBasis", "fraInput", 468, 45, 56, 22, ""),
    ("Label", "lblConc", "fraInput", 10, 71, 58, 16, ""),
    ("TextBox", "txtConc", "fraInput", 72, 68, 390, 22, "0.5"),
    ("CommandButton", "btnPickConc", "fraInput", 468, 67, 56, 22, ""),
    ("Label", "lblTemp", "fraInput", 10, 93, 58, 16, ""),
    ("TextBox", "txtTemp", "fraInput", 72, 90, 130, 22, "25"),
    ("CommandButton", "btnPickTemp", "fraInput", 208, 89, 56, 22, ""),
    ("Label", "lblUnit", "fraInput", 270, 93, 44, 16, ""),
    ("ComboBox", "cboUnit", "fraInput", 318, 90, 50, 22, None),
    ("CheckBox", "chkAbsolute", "fraInput", 376, 90, 148, 22, ""),
    ("Label", "lblTarget", "fraInput", 10, 115, 58, 16, ""),
    ("TextBox", "txtTarget", "fraInput", 72, 112, 390, 22, ""),
    ("CommandButton", "btnPickTarget", "fraInput", 468, 111, 56, 22, ""),
    ("Frame", "fraPreview", None, 12, 370, 536, 108, None),
    ("Label", "lblPreviewTitle", "fraPreview", 10, 5, 280, 16, ""),
    ("Label", "lblLayout", "fraPreview", 10, 24, 42, 16, ""),
    ("ComboBox", "cboLayout", "fraPreview", 56, 21, 110, 22, None),
    ("CheckBox", "chkIncludeHeader", "fraPreview", 174, 23, 120, 22, ""),
    ("Label", "lblResultValue", "fraPreview", 300, 22, 226, 20, ""),
    ("TextBox", "txtPreview", "fraPreview", 10, 46, 516, 52, ""),
    ("Label", "lblHint", None, 12, 482, 340, 18, ""),
    ("CheckBox", "chkKeepOpen", None, 360, 483, 188, 18, ""),
    ("CommandButton", "btnInsert", None, 12, 504, 150, 26, ""),
    ("CommandButton", "btnInsertValue", None, 170, 504, 130, 26, ""),
    ("CommandButton", "btnClose", None, 468, 504, 80, 26, ""),
)

FORM_CONTROL_NAMES = tuple(control[1] for control in FORM_CONTROLS)
CAPTIONED_KINDS = frozenset({"Label", "CommandButton", "CheckBox"})

OPEN_EVENT = """Option Explicit

Private Sub Workbook_Open()
    ' Ask the host to resolve the macro before it binds worksheet formulas.
    On Error Resume Next
    Application.Run "EGASP", "rho", "vf", 0.5, 25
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
                    description = root.find(f"{{{DC_NS}}}description")
                    if description is None:
                        description = ET.SubElement(root, f"{{{DC_NS}}}description")
                    description.text = f"EGASP build {version}"
                    # xsi:type="dcterms:W3CDTF" 引用的前缀必须与 XML 声明一致。
                    ET.register_namespace("dcterms", DCTERMS_NS)
                    data = ET.tostring(root, encoding="UTF-8", xml_declaration=True)
                destination.writestr(item, data)
            destination.write(ADDIN_SOURCE / "customUI.xml", RIBBON_PART)
        temp.replace(output)
    finally:
        temp.unlink(missing_ok=True)


def add_query_form(workbook) -> None:
    """Build the designer surface and install the ASCII code-behind."""
    form = workbook.add_form(FORM_NAME, caption="EGASP", width=FORM_WIDTH, height=FORM_HEIGHT)
    for kind, name, container, left, top, width, height, text in FORM_CONTROLS:
        control = form.add_control(
            kind, name, container=container, left=left, top=top, width=width, height=height
        )
        if text is None:
            continue
        control.set_property("Caption" if kind in CAPTIONED_KINDS else "Value", text)
    workbook.set_module(FORM_NAME, (ADDIN_SOURCE / "frmEGASPQuery.bas").read_text(encoding="ascii"))


def check_query_panel(workbook) -> None:
    """Fail the build when the query panel or its entry point went missing."""
    native = workbook.get_module("EGASP_Native")
    if "EGASP_OpenQueryPanel" not in native:
        raise ValueError("自检未通过：EGASP_Native 缺少 EGASP_OpenQueryPanel")
    if "EGASP_BuildFormula" in native:
        raise ValueError("自检未通过：公式辅助函数未隔离到 EGASP_QueryHelpers")
    helpers = workbook.get_module(HELPERS_MODULE)
    if "Option Private Module" not in helpers:
        raise ValueError("自检未通过：EGASP_QueryHelpers 缺少 Option Private Module")
    for symbol in (
        "EGASP_BuildFormula",
        "EGASP_ParseFormula",
        "EGASP_NormalizeNumber",
        "EGASP_QueryPanelSelfTest",
        "EGASP_BatchInsertForTest",
        "EGASP_GroupPersistSave",
        "EGASP_GroupPersistRead",
        "EGASP_GroupPersistDelete",
        "EGASP_GroupComboForTest",
        "EGASP_GroupSelectionForTest",
        "EGASP_LanguageForTest",
        "EGASP_SinglePreviewForTest",
    ):
        if symbol not in helpers:
            raise ValueError(f"自检未通过：EGASP_QueryHelpers 缺少 {symbol}")
    code = workbook.get_module(FORM_NAME)
    if "Attribute VB_Name" not in code:
        raise ValueError("自检未通过：窗体代码丢失 Attribute VB_* 头部")
    if "UserForm_Initialize" not in code:
        raise ValueError("自检未通过：窗体代码未写入初始化事件")
    for symbol in ("InsertBatch", "SaveGroupForTest", "ApplyTheme", "chkProp0"):
        if symbol not in code:
            raise ValueError(f"自检未通过：窗体代码缺少 {symbol}")
    forms = {form.name: form for form in workbook.forms()}
    if FORM_NAME not in forms:
        raise ValueError("自检未通过：加载项缺少 frmEGASPQuery 窗体")
    controls = {control.name for control in forms[FORM_NAME].walk()}
    missing = sorted(set(FORM_CONTROL_NAMES) - controls)
    if missing:
        raise ValueError(f"自检未通过：窗体缺少控件 {', '.join(missing)}")
    if not any(reference.name == "MSForms" for reference in workbook.references()):
        raise ValueError("自检未通过：加载项缺少 MSForms 引用")


def check_ribbon(path: Path) -> None:
    """Fail the build when the ribbon entry point is not wired up."""
    with ZipFile(path) as bundle:
        ribbon = bundle.read(RIBBON_PART).decode("utf-8")
    if "EGASP_QueryGroup" not in ribbon or 'onAction="EGASP_OpenQueryPanel"' not in ribbon:
        raise ValueError("自检未通过：功能区未接入 EGASP_OpenQueryPanel")


def build_xlam(output: Path) -> None:
    from pyopenvba import ExcelFile

    version = runpy.run_path(str(ROOT / "src/egasp/version.py"))["__version__"]
    with TemporaryDirectory(dir=output.parent) as staging:
        stage = Path(staging)
        addin = stage / output.name
        help_file = stage / HELP_SOURCE.name
        shutil.copyfile(HELP_SOURCE, help_file)
        with ExcelFile.create_new(addin) as workbook:
            workbook.vba_project().rename_module("Module1", "EGASP_Native")
            workbook.set_module("EGASP_Native", (ADDIN_SOURCE / "EGASP_Native.bas").read_text(encoding="ascii"))
            workbook.vba_project().add_module(
                HELPERS_MODULE, (ADDIN_SOURCE / "EGASP_QueryHelpers.bas").read_text(encoding="ascii")
            )
            workbook.set_module("ThisWorkbook", OPEN_EVENT)
            add_query_form(workbook)
            workbook.save()
        add_ribbon(addin, version)
        check_ribbon(addin)
        with ExcelFile(addin) as workbook:
            if "Workbook_Open" not in workbook.get_module("ThisWorkbook"):
                raise ValueError("自检未通过：Workbook_Open 启动事件未写入加载项")
            if "EGASP_HelpRibbon" not in workbook.get_module("EGASP_Native"):
                raise ValueError("自检未通过：加载项未写入表格帮助回调")
            check_query_panel(workbook)
        help_file.replace(output.parent / help_file.name)
        addin.replace(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--replace", action="store_true", help="构建成功后替换载荷里已有的 EGASP.xlam")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.name != "EGASP.xlam" or not output.parent.is_dir():
        parser.error(f"请指定已有载荷目录下的 EGASP.xlam：{output}")
    if output.exists() and not args.replace:
        parser.error(f"EGASP.xlam 已存在，替换已有文件需使用 --replace：{output}")
    _step(f"使用 pyOpenVBA {installed_version('pyopenvba')} 生成 EGASP.xlam（VBA 模块 + 功能区）…")
    try:
        if args.replace and (output.parent / "egasp_bridge.dll").is_file():
            from spreadsheet_candidate import validate_bridge_payload

            validate_bridge_payload(output.parent)
        build_xlam(output)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"✗ 生成 EGASP.xlam 失败：{exc}\n")
    _ok(f"加载项已写入：{output}")


if __name__ == "__main__":
    main()
