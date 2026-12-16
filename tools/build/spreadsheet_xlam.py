"""从 VBA 源码生成 EGASP 表格加载项。"""

import argparse
import runpy
import shutil
import struct
import xml.etree.ElementTree as ET
from importlib.metadata import version as installed_version
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from uuid import UUID
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[2]
ADDIN_SOURCE = ROOT / "addin"
HELP_SOURCE = ROOT / "docs/EGASP-Spreadsheet-Help.html"
LOGO_SOURCE = ADDIN_SOURCE / "egasp-logo.bmp"
STD_PICTURE_GUID = UUID("0BE35204-8F91-11CE-9DE3-00AA004BB851").bytes_le
PICTURE_PREAMBLE = 0x0000746C
IMAGE_PICTURE_BIT = 10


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
FORM_WIDTH = 540
FORM_HEIGHT = 375
# 窗体 VB_Base 的两个固定 GUID：pyopenvba 默认用 uuid4 生成，会破坏整包
# 字节可复现性；这里钉死为常量，保证同一源码重复构建产物一致。
FORM_BASE_GUID = "{5B9D6A82-8F91-11CE-9DE3-00AA004BB851}"
FORM_INSTANCE_GUID = "{7C3F1A20-2B4D-4E6A-9C11-88A1B2C3D4E5}"


# (kind, name, container, left, top, width, height, caption-or-value)
FORM_CONTROLS = (
    ("Frame", "fraBanner", None, 0, 0, 540, 44, None),
    ("Image", "imgLogo", "fraBanner", 10, 3, 32, 32, None),
    ("Label", "lblBrand", "fraBanner", 50, 10, 256, 18, ""),
    ("Label", "lblUnitSys", "fraBanner", 314, 11, 48, 16, ""),
    ("ComboBox", "cboUnitSys", "fraBanner", 368, 9, 114, 20, None),
    ("CommandButton", "btnLang", "fraBanner", 490, 9, 42, 20, "EN"),
    ("Label", "lblHeaderLine", None, 0, 43, 540, 1, ""),
    ("Frame", "fraGroup", None, 4, 50, 284, 160, None),
    ("Label", "lblGroupTitle", "fraGroup", 6, 4, 100, 14, ""),
    ("Label", "lblGroupHint", "fraGroup", 164, 5, 112, 14, ""),
    ("Label", "lblGroup", "fraGroup", 6, 23, 28, 16, ""),
    ("ComboBox", "cboGroup", "fraGroup", 36, 20, 78, 20, None),
    ("CommandButton", "btnSaveGroup", "fraGroup", 117, 20, 52, 20, ""),
    ("CommandButton", "btnDeleteGroup", "fraGroup", 171, 20, 40, 20, ""),
    ("CommandButton", "btnSelectAll", "fraGroup", 213, 20, 30, 20, ""),
    ("CommandButton", "btnReset", "fraGroup", 245, 20, 32, 20, ""),
    ("Frame", "fraProp0", "fraGroup", 4, 42, 88, 34, None),
    ("CheckBox", "chkProp0", "fraProp0", 1, 9, 14, 14, ""),
    ("Label", "lblPropName0", "fraProp0", 15, 1, 67, 14, "rho"),
    ("Label", "lblPropCode0", "fraProp0", 15, 15, 67, 13, "rho"),
    ("Frame", "fraProp1", "fraGroup", 95, 42, 88, 34, None),
    ("CheckBox", "chkProp1", "fraProp1", 1, 9, 14, 14, ""),
    ("Label", "lblPropName1", "fraProp1", 15, 1, 67, 14, "cp"),
    ("Label", "lblPropCode1", "fraProp1", 15, 15, 67, 13, "cp"),
    ("Frame", "fraProp2", "fraGroup", 186, 42, 88, 34, None),
    ("CheckBox", "chkProp2", "fraProp2", 1, 9, 14, 14, ""),
    ("Label", "lblPropName2", "fraProp2", 15, 1, 67, 14, "h"),
    ("Label", "lblPropCode2", "fraProp2", 15, 15, 67, 13, "h"),
    ("Frame", "fraProp3", "fraGroup", 4, 80, 88, 34, None),
    ("CheckBox", "chkProp3", "fraProp3", 1, 9, 14, 14, ""),
    ("Label", "lblPropName3", "fraProp3", 15, 1, 67, 14, "k"),
    ("Label", "lblPropCode3", "fraProp3", 15, 15, 67, 13, "k"),
    ("Frame", "fraProp4", "fraGroup", 95, 80, 88, 34, None),
    ("CheckBox", "chkProp4", "fraProp4", 1, 9, 14, 14, ""),
    ("Label", "lblPropName4", "fraProp4", 15, 1, 67, 14, "mu"),
    ("Label", "lblPropCode4", "fraProp4", 15, 15, 67, 13, "mu"),
    ("Frame", "fraProp5", "fraGroup", 186, 80, 88, 34, None),
    ("CheckBox", "chkProp5", "fraProp5", 1, 9, 14, 14, ""),
    ("Label", "lblPropName5", "fraProp5", 15, 1, 67, 14, "tf"),
    ("Label", "lblPropCode5", "fraProp5", 15, 15, 67, 13, "tf"),
    ("Frame", "fraProp6", "fraGroup", 4, 118, 88, 34, None),
    ("CheckBox", "chkProp6", "fraProp6", 1, 9, 14, 14, ""),
    ("Label", "lblPropName6", "fraProp6", 15, 1, 67, 14, "tb"),
    ("Label", "lblPropCode6", "fraProp6", 15, 15, 67, 13, "tb"),
    ("Frame", "fraProp7", "fraGroup", 95, 118, 88, 34, None),
    ("CheckBox", "chkProp7", "fraProp7", 1, 9, 14, 14, ""),
    ("Label", "lblPropName7", "fraProp7", 15, 1, 67, 14, "mf"),
    ("Label", "lblPropCode7", "fraProp7", 15, 15, 67, 13, "mf"),
    ("Frame", "fraProp8", "fraGroup", 186, 118, 88, 34, None),
    ("CheckBox", "chkProp8", "fraProp8", 1, 9, 14, 14, ""),
    ("Label", "lblPropName8", "fraProp8", 15, 1, 67, 14, "vf"),
    ("Label", "lblPropCode8", "fraProp8", 15, 15, 67, 13, "vf"),
    ("Frame", "fraInput", None, 292, 50, 233, 160, None),
    ("Label", "lblInputTitle", "fraInput", 6, 4, 200, 14, ""),
    ("Label", "lblBasis", "fraInput", 6, 23, 48, 16, ""),
    ("ComboBox", "cboBasis", "fraInput", 56, 20, 95, 20, None),
    ("CheckBox", "chkCellBasis", "fraInput", 157, 20, 68, 20, ""),
    ("TextBox", "txtBasis", "fraInput", 56, 44, 127, 20, ""),
    ("CommandButton", "btnPickBasis", "fraInput", 187, 44, 38, 20, ""),
    ("Label", "lblConc", "fraInput", 6, 47, 48, 16, ""),
    ("TextBox", "txtConc", "fraInput", 56, 44, 127, 20, "0.5"),
    ("CommandButton", "btnPickConc", "fraInput", 187, 44, 38, 20, ""),
    ("Label", "lblTemp", "fraInput", 6, 69, 48, 16, ""),
    ("TextBox", "txtTemp", "fraInput", 56, 66, 81, 20, "25"),
    ("ComboBox", "cboUnit", "fraInput", 141, 66, 42, 20, None),
    ("CommandButton", "btnPickTemp", "fraInput", 187, 66, 38, 20, ""),
    ("Label", "lblTarget", "fraInput", 6, 91, 48, 16, ""),
    ("TextBox", "txtTarget", "fraInput", 56, 88, 127, 20, ""),
    ("CommandButton", "btnPickTarget", "fraInput", 187, 88, 38, 20, ""),
    ("CheckBox", "chkAbsolute", "fraInput", 56, 110, 169, 18, ""),
    ("Frame", "fraPreview", None, 4, 214, 532, 111, None),
    ("Label", "lblPreviewTitle", "fraPreview", 8, 3, 70, 14, ""),
    ("Label", "lblPreviewName", "fraPreview", 80, 3, 106, 14, ""),
    ("Label", "lblResultValue", "fraPreview", 8, 19, 110, 28, ""),
    ("Label", "lblResultUnit", "fraPreview", 122, 27, 64, 16, ""),
    ("Label", "lblDivider", "fraPreview", 192, 18, 1, 57, ""),
    ("Label", "lblFormulaTitle", "fraPreview", 200, 3, 324, 14, ""),
    ("TextBox", "txtPreview", "fraPreview", 200, 18, 324, 57, ""),
    ("Label", "lblBatchSep", "fraPreview", 8, 79, 516, 1, ""),
    ("Label", "lblLayout", "fraPreview", 8, 86, 50, 14, ""),
    ("ComboBox", "cboLayout", "fraPreview", 62, 83, 110, 20, None),
    ("CheckBox", "chkIncludeHeader", "fraPreview", 178, 83, 88, 20, ""),
    ("Label", "lblBatchHint", "fraPreview", 274, 86, 250, 14, ""),
    ("Frame", "fraFooter", None, 0, 329, 540, 44, None),
    ("CheckBox", "chkKeepOpen", "fraFooter", 8, 13, 274, 18, ""),
    ("CommandButton", "btnClose", "fraFooter", 290, 10, 58, 24, ""),
    ("CommandButton", "btnInsertValue", "fraFooter", 353, 10, 86, 24, ""),
    ("CommandButton", "btnInsert", "fraFooter", 444, 10, 88, 24, ""),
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
FIXED_ZIP_TIME = (1980, 1, 1, 0, 0, 0)


def _fixed_info(name: str, external_attr: int = 0) -> ZipInfo:
    """构造固定时间戳的 ZIP 条目，保证同一源码重复构建字节一致。"""
    info = ZipInfo(name, date_time=FIXED_ZIP_TIME)
    info.compress_type = ZIP_DEFLATED
    info.create_system = 0
    info.external_attr = external_attr
    return info


def _fixed_zip_info(item: ZipInfo) -> ZipInfo:
    return _fixed_info(item.filename, item.external_attr)


def add_ribbon(output: Path, version: str) -> None:
    with NamedTemporaryFile(dir=output.parent, prefix=f".{output.stem}-", suffix=".zip", delete=False) as handle:
        temp = Path(handle.name)
    try:
        with ZipFile(output) as source, ZipFile(temp, "w") as destination:
            for item in source.infolist():
                data = source.read(item)
                if item.filename == "_rels/.rels":
                    root = ET.fromstring(data)
                    ET.SubElement(
                        root,
                        f"{{{REL_NS}}}Relationship",
                        {
                            "Id": "rIdEGASPRibbon",
                            "Type": "http://schemas.microsoft.com/office/2007/relationships/ui/extensibility",
                            "Target": RIBBON_PART,
                        },
                    )
                    data = ET.tostring(root, encoding="UTF-8", xml_declaration=True)
                elif item.filename == "[Content_Types].xml":
                    root = ET.fromstring(data)
                    ET.SubElement(
                        root,
                        f"{{{TYPES_NS}}}Override",
                        PartName=f"/{RIBBON_PART}",
                        ContentType="application/xml",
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
                destination.writestr(_fixed_zip_info(item), data)
            with (ADDIN_SOURCE / "customUI.xml").open("rb") as ribbon:
                destination.writestr(_fixed_info(RIBBON_PART), ribbon.read())
        temp.replace(output)
    finally:
        temp.unlink(missing_ok=True)


def embedded_picture(bmp: bytes) -> bytes:
    """Wrap a BMP in the MSForms GuidAndPicture payload for an Image control."""
    return STD_PICTURE_GUID + struct.pack("<II", PICTURE_PREAMBLE, len(bmp)) + bmp


def add_query_form(workbook) -> None:
    """Build the designer surface and install the ASCII code-behind."""
    import pyopenvba.forms as forms

    calls = 0

    def _fixed_form_guid() -> str:
        """每次构建独立计数，按调用次序轮流返回 base / instance 两个固定窗体 GUID。"""
        nonlocal calls
        calls += 1
        return FORM_BASE_GUID if calls % 2 else FORM_INSTANCE_GUID

    forms._guid = _fixed_form_guid
    form = workbook.add_form(FORM_NAME, caption="", width=FORM_WIDTH, height=FORM_HEIGHT)
    picture = embedded_picture(LOGO_SOURCE.read_bytes())
    for kind, name, container, left, top, width, height, text in FORM_CONTROLS:
        control = form.add_control(kind, name, container=container, left=left, top=top, width=width, height=height)
        if name == "imgLogo":
            record = control.record
            if record is None:
                raise ValueError("自检未通过：imgLogo 控件没有属性记录")
            # Store the logo inside the form stream so the .xlam is self-contained.
            record.mask |= 1 << IMAGE_PICTURE_BIT
            record.values["Picture"] = 0xFFFF
            record.pictures["Picture"] = picture
        if kind == "Frame":
            # Design-time frames must not carry a caption; the runtime theme
            # owns every visible string so a stale "EGASP" never flashes.
            control.set_property("Caption", "")
            continue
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
    logo = forms[FORM_NAME].control("imgLogo").record
    expected = embedded_picture(LOGO_SOURCE.read_bytes())
    if logo is None or logo.pictures.get("Picture") != expected:
        raise ValueError("自检未通过：imgLogo 未内嵌有效 Logo")
    if logo.values.get("Picture") != 0xFFFF or not logo.mask & (1 << IMAGE_PICTURE_BIT):
        raise ValueError("自检未通过：imgLogo 的 Picture 流未按 MSForms 格式登记")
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
