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
LOGO_SOURCE = ADDIN_SOURCE / "egasp-logo.bmp"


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
FORM_WIDTH = 660
FORM_HEIGHT = 452

# (kind, name, container, left, top, width, height, caption-or-value)
FORM_CONTROLS = (
    ("Frame", "fraBanner", None, 0, 0, 660, 54, None),
    ("Image", "imgLogo", "fraBanner", 12, 6, 42, 42, None),
    ("Label", "lblLogoFallback", "fraBanner", 12, 6, 42, 42, ""),
    ("Label", "lblBrand", "fraBanner", 62, 8, 300, 20, "EGASP"),
    ("Label", "lblSubtitle", "fraBanner", 62, 29, 380, 16, ""),
    ("CommandButton", "btnLang", "fraBanner", 586, 13, 58, 26, "EN"),
    ("Frame", "fraGroup", None, 12, 60, 346, 182, None),
    ("Label", "lblGroupTitle", "fraGroup", 8, 5, 180, 16, ""),
    ("Label", "lblGroupHint", "fraGroup", 200, 6, 138, 16, ""),
    ("Label", "lblGroup", "fraGroup", 8, 30, 38, 16, ""),
    ("ComboBox", "cboGroup", "fraGroup", 48, 27, 96, 22, None),
    ("CommandButton", "btnSaveGroup", "fraGroup", 148, 27, 56, 22, ""),
    ("CommandButton", "btnDeleteGroup", "fraGroup", 208, 27, 46, 22, ""),
    ("CommandButton", "btnSelectAll", "fraGroup", 258, 27, 36, 22, ""),
    ("CommandButton", "btnReset", "fraGroup", 298, 27, 38, 22, ""),
    ("Frame", "fraProp0", "fraGroup", 8, 54, 106, 34, None),
    ("CheckBox", "chkProp0", "fraProp0", 4, 6, 16, 16, ""),
    ("Label", "lblPropName0", "fraProp0", 24, 3, 78, 14, "rho"),
    ("Label", "lblPropCode0", "fraProp0", 24, 17, 78, 12, "rho"),
    ("Frame", "fraProp1", "fraGroup", 118, 54, 106, 34, None),
    ("CheckBox", "chkProp1", "fraProp1", 4, 6, 16, 16, ""),
    ("Label", "lblPropName1", "fraProp1", 24, 3, 78, 14, "cp"),
    ("Label", "lblPropCode1", "fraProp1", 24, 17, 78, 12, "cp"),
    ("Frame", "fraProp2", "fraGroup", 228, 54, 106, 34, None),
    ("CheckBox", "chkProp2", "fraProp2", 4, 6, 16, 16, ""),
    ("Label", "lblPropName2", "fraProp2", 24, 3, 78, 14, "h"),
    ("Label", "lblPropCode2", "fraProp2", 24, 17, 78, 12, "h"),
    ("Frame", "fraProp3", "fraGroup", 8, 92, 106, 34, None),
    ("CheckBox", "chkProp3", "fraProp3", 4, 6, 16, 16, ""),
    ("Label", "lblPropName3", "fraProp3", 24, 3, 78, 14, "k"),
    ("Label", "lblPropCode3", "fraProp3", 24, 17, 78, 12, "k"),
    ("Frame", "fraProp4", "fraGroup", 118, 92, 106, 34, None),
    ("CheckBox", "chkProp4", "fraProp4", 4, 6, 16, 16, ""),
    ("Label", "lblPropName4", "fraProp4", 24, 3, 78, 14, "mu"),
    ("Label", "lblPropCode4", "fraProp4", 24, 17, 78, 12, "mu"),
    ("Frame", "fraProp5", "fraGroup", 228, 92, 106, 34, None),
    ("CheckBox", "chkProp5", "fraProp5", 4, 6, 16, 16, ""),
    ("Label", "lblPropName5", "fraProp5", 24, 3, 78, 14, "tf"),
    ("Label", "lblPropCode5", "fraProp5", 24, 17, 78, 12, "tf"),
    ("Frame", "fraProp6", "fraGroup", 8, 130, 106, 34, None),
    ("CheckBox", "chkProp6", "fraProp6", 4, 6, 16, 16, ""),
    ("Label", "lblPropName6", "fraProp6", 24, 3, 78, 14, "tb"),
    ("Label", "lblPropCode6", "fraProp6", 24, 17, 78, 12, "tb"),
    ("Frame", "fraProp7", "fraGroup", 118, 130, 106, 34, None),
    ("CheckBox", "chkProp7", "fraProp7", 4, 6, 16, 16, ""),
    ("Label", "lblPropName7", "fraProp7", 24, 3, 78, 14, "mf"),
    ("Label", "lblPropCode7", "fraProp7", 24, 17, 78, 12, "mf"),
    ("Frame", "fraProp8", "fraGroup", 228, 130, 106, 34, None),
    ("CheckBox", "chkProp8", "fraProp8", 4, 6, 16, 16, ""),
    ("Label", "lblPropName8", "fraProp8", 24, 3, 78, 14, "vf"),
    ("Label", "lblPropCode8", "fraProp8", 24, 17, 78, 12, "vf"),
    ("Frame", "fraInput", None, 370, 60, 278, 182, None),
    ("Label", "lblInputTitle", "fraInput", 8, 5, 200, 16, ""),
    ("Label", "lblBasis", "fraInput", 8, 31, 60, 16, ""),
    ("ComboBox", "cboBasis", "fraInput", 72, 27, 120, 22, None),
    ("CheckBox", "chkCellBasis", "fraInput", 196, 27, 74, 22, ""),
    ("TextBox", "txtBasis", "fraInput", 72, 52, 156, 22, ""),
    ("CommandButton", "btnPickBasis", "fraInput", 232, 51, 38, 22, ""),
    ("Label", "lblConc", "fraInput", 8, 83, 60, 16, ""),
    ("TextBox", "txtConc", "fraInput", 72, 80, 156, 22, "0.5"),
    ("CommandButton", "btnPickConc", "fraInput", 232, 79, 38, 22, ""),
    ("Label", "lblTemp", "fraInput", 8, 109, 60, 16, ""),
    ("TextBox", "txtTemp", "fraInput", 72, 106, 104, 22, "25"),
    ("ComboBox", "cboUnit", "fraInput", 180, 106, 48, 22, None),
    ("CommandButton", "btnPickTemp", "fraInput", 232, 105, 38, 22, ""),
    ("Label", "lblTarget", "fraInput", 8, 135, 60, 16, ""),
    ("TextBox", "txtTarget", "fraInput", 72, 132, 156, 22, ""),
    ("CommandButton", "btnPickTarget", "fraInput", 232, 131, 38, 22, ""),
    ("CheckBox", "chkAbsolute", "fraInput", 72, 158, 196, 18, ""),
    ("Frame", "fraPreview", None, 12, 248, 636, 120, None),
    ("Label", "lblPreviewTitle", "fraPreview", 8, 4, 200, 16, ""),
    ("Label", "lblPreviewName", "fraPreview", 10, 24, 196, 14, ""),
    ("Label", "lblResultValue", "fraPreview", 10, 38, 196, 34, ""),
    ("Label", "lblDivider", "fraPreview", 216, 24, 1, 54, ""),
    ("Label", "lblFormulaTitle", "fraPreview", 224, 24, 300, 14, ""),
    ("TextBox", "txtPreview", "fraPreview", 224, 38, 402, 42, ""),
    ("Label", "lblBatchSep", "fraPreview", 10, 84, 616, 1, ""),
    ("Label", "lblLayout", "fraPreview", 10, 92, 50, 16, ""),
    ("ComboBox", "cboLayout", "fraPreview", 64, 88, 92, 22, None),
    ("CheckBox", "chkIncludeHeader", "fraPreview", 162, 88, 124, 22, ""),
    ("Label", "lblBatchHint", "fraPreview", 292, 92, 334, 16, ""),
    ("Frame", "fraFooter", None, 0, 376, 660, 76, None),
    ("CheckBox", "chkKeepOpen", "fraFooter", 14, 28, 180, 20, ""),
    ("CommandButton", "btnClose", "fraFooter", 380, 22, 68, 32, ""),
    ("CommandButton", "btnInsertValue", "fraFooter", 454, 22, 94, 32, ""),
    ("CommandButton", "btnInsert", "fraFooter", 554, 22, 92, 32, ""),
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
    for symbol in (
        "InsertBatch",
        "SaveGroupForTest",
        "ApplyTheme",
        "ApplyLogo",
        "LayoutInputRows",
        "UpdatePropertyCards",
        "chkProp0",
        "imgLogo",
    ):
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
    if not LOGO_SOURCE.is_file():
        raise ValueError(f"缺少加载项 Logo：{LOGO_SOURCE}，请先运行 generate_icon.py --logo-only")
    with TemporaryDirectory(dir=output.parent) as staging:
        stage = Path(staging)
        addin = stage / output.name
        help_file = stage / HELP_SOURCE.name
        logo_file = stage / LOGO_SOURCE.name
        shutil.copyfile(HELP_SOURCE, help_file)
        shutil.copyfile(LOGO_SOURCE, logo_file)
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
        logo_file.replace(output.parent / logo_file.name)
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
