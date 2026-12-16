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
FORM_WIDTH = 720
FORM_HEIGHT = 480
# 窗体 VB_Base 的两个固定 GUID：pyopenvba 默认用 uuid4 生成，会破坏整包
# 字节可复现性；这里钉死为常量，保证同一源码重复构建产物一致。
FORM_BASE_GUID = "{5B9D6A82-8F91-11CE-9DE3-00AA004BB851}"
FORM_INSTANCE_GUID = "{7C3F1A20-2B4D-4E6A-9C11-88A1B2C3D4E5}"


# (kind, name, container, left, top, width, height, caption-or-value)
FORM_CONTROLS = (
    ("Frame", "fraBanner", None, 0, 0, 720, 62, None),
    ("Image", "imgLogo", "fraBanner", 14, 9, 44, 44, None),
    ("Label", "lblBrand", "fraBanner", 68, 14, 300, 30, ""),
    ("Label", "lblUnitSys", "fraBanner", 400, 15, 64, 20, ""),
    ("ComboBox", "cboUnitSys", "fraBanner", 468, 10, 150, 26, None),
    ("CommandButton", "btnLang", "fraBanner", 648, 17, 58, 28, "EN"),
    ("Label", "lblHeaderLine", None, 0, 61, 720, 1, ""),
    ("Frame", "fraGroup", None, 12, 72, 380, 212, None),
    ("Label", "lblGroupTitle", "fraGroup", 10, 6, 220, 20, ""),
    ("Label", "lblGroupHint", "fraGroup", 250, 8, 120, 18, ""),
    ("Label", "lblGroup", "fraGroup", 10, 38, 42, 20, ""),
    ("ComboBox", "cboGroup", "fraGroup", 54, 34, 94, 24, None),
    ("CommandButton", "btnSaveGroup", "fraGroup", 152, 34, 66, 24, ""),
    ("CommandButton", "btnDeleteGroup", "fraGroup", 222, 34, 52, 24, ""),
    ("CommandButton", "btnSelectAll", "fraGroup", 278, 34, 40, 24, ""),
    ("CommandButton", "btnReset", "fraGroup", 322, 34, 46, 24, ""),
    ("Frame", "fraProp0", "fraGroup", 10, 62, 116, 42, None),
    ("CheckBox", "chkProp0", "fraProp0", 5, 10, 16, 16, ""),
    ("Label", "lblPropName0", "fraProp0", 26, 4, 86, 18, "rho"),
    ("Label", "lblPropCode0", "fraProp0", 26, 24, 86, 16, "rho"),
    ("Frame", "fraProp1", "fraGroup", 132, 62, 116, 42, None),
    ("CheckBox", "chkProp1", "fraProp1", 5, 10, 16, 16, ""),
    ("Label", "lblPropName1", "fraProp1", 26, 4, 86, 18, "cp"),
    ("Label", "lblPropCode1", "fraProp1", 26, 24, 86, 16, "cp"),
    ("Frame", "fraProp2", "fraGroup", 254, 62, 116, 42, None),
    ("CheckBox", "chkProp2", "fraProp2", 5, 10, 16, 16, ""),
    ("Label", "lblPropName2", "fraProp2", 26, 4, 86, 18, "h"),
    ("Label", "lblPropCode2", "fraProp2", 26, 24, 86, 16, "h"),
    ("Frame", "fraProp3", "fraGroup", 10, 108, 116, 42, None),
    ("CheckBox", "chkProp3", "fraProp3", 5, 10, 16, 16, ""),
    ("Label", "lblPropName3", "fraProp3", 26, 4, 86, 18, "k"),
    ("Label", "lblPropCode3", "fraProp3", 26, 24, 86, 16, "k"),
    ("Frame", "fraProp4", "fraGroup", 132, 108, 116, 42, None),
    ("CheckBox", "chkProp4", "fraProp4", 5, 10, 16, 16, ""),
    ("Label", "lblPropName4", "fraProp4", 26, 4, 86, 18, "mu"),
    ("Label", "lblPropCode4", "fraProp4", 26, 24, 86, 16, "mu"),
    ("Frame", "fraProp5", "fraGroup", 254, 108, 116, 42, None),
    ("CheckBox", "chkProp5", "fraProp5", 5, 10, 16, 16, ""),
    ("Label", "lblPropName5", "fraProp5", 26, 4, 86, 18, "tf"),
    ("Label", "lblPropCode5", "fraProp5", 26, 24, 86, 16, "tf"),
    ("Frame", "fraProp6", "fraGroup", 10, 154, 116, 42, None),
    ("CheckBox", "chkProp6", "fraProp6", 5, 10, 16, 16, ""),
    ("Label", "lblPropName6", "fraProp6", 26, 4, 86, 18, "tb"),
    ("Label", "lblPropCode6", "fraProp6", 26, 24, 86, 16, "tb"),
    ("Frame", "fraProp7", "fraGroup", 132, 154, 116, 42, None),
    ("CheckBox", "chkProp7", "fraProp7", 5, 10, 16, 16, ""),
    ("Label", "lblPropName7", "fraProp7", 26, 4, 86, 18, "mf"),
    ("Label", "lblPropCode7", "fraProp7", 26, 24, 86, 16, "mf"),
    ("Frame", "fraProp8", "fraGroup", 254, 154, 116, 42, None),
    ("CheckBox", "chkProp8", "fraProp8", 5, 10, 16, 16, ""),
    ("Label", "lblPropName8", "fraProp8", 26, 4, 86, 18, "vf"),
    ("Label", "lblPropCode8", "fraProp8", 26, 24, 86, 16, "vf"),
    ("Frame", "fraInput", None, 400, 72, 308, 212, None),
    ("Label", "lblInputTitle", "fraInput", 10, 6, 240, 20, ""),
    ("Label", "lblBasis", "fraInput", 10, 38, 64, 20, ""),
    ("ComboBox", "cboBasis", "fraInput", 78, 34, 112, 24, None),
    ("CheckBox", "chkCellBasis", "fraInput", 196, 34, 100, 24, ""),
    ("TextBox", "txtBasis", "fraInput", 78, 62, 176, 24, ""),
    ("CommandButton", "btnPickBasis", "fraInput", 258, 61, 38, 24, ""),
    ("Label", "lblConc", "fraInput", 10, 68, 64, 20, ""),
    ("TextBox", "txtConc", "fraInput", 78, 64, 176, 24, "0.5"),
    ("CommandButton", "btnPickConc", "fraInput", 258, 63, 38, 24, ""),
    ("Label", "lblTemp", "fraInput", 10, 98, 64, 20, ""),
    ("TextBox", "txtTemp", "fraInput", 78, 94, 110, 24, "25"),
    ("ComboBox", "cboUnit", "fraInput", 192, 94, 52, 24, None),
    ("CommandButton", "btnPickTemp", "fraInput", 248, 93, 48, 24, ""),
    ("Label", "lblTarget", "fraInput", 10, 128, 64, 20, ""),
    ("TextBox", "txtTarget", "fraInput", 78, 124, 176, 24, ""),
    ("CommandButton", "btnPickTarget", "fraInput", 258, 123, 38, 24, ""),
    ("CheckBox", "chkAbsolute", "fraInput", 78, 154, 210, 20, ""),
    ("Frame", "fraPreview", None, 12, 290, 696, 124, None),
    ("Label", "lblPreviewTitle", "fraPreview", 10, 6, 200, 20, ""),
    ("Label", "lblPreviewName", "fraPreview", 12, 28, 220, 18, ""),
    ("Label", "lblResultValue", "fraPreview", 12, 44, 160, 36, ""),
    ("Label", "lblResultUnit", "fraPreview", 176, 54, 110, 24, ""),
    ("Label", "lblDivider", "fraPreview", 290, 28, 1, 56, ""),
    ("Label", "lblFormulaTitle", "fraPreview", 302, 28, 300, 18, ""),
    ("TextBox", "txtPreview", "fraPreview", 302, 46, 386, 44, ""),
    ("Label", "lblBatchSep", "fraPreview", 12, 94, 672, 1, ""),
    ("Label", "lblLayout", "fraPreview", 12, 102, 64, 20, ""),
    ("ComboBox", "cboLayout", "fraPreview", 80, 98, 120, 24, None),
    ("CheckBox", "chkIncludeHeader", "fraPreview", 206, 98, 140, 24, ""),
    ("Label", "lblBatchHint", "fraPreview", 352, 102, 332, 20, ""),
    ("Frame", "fraFooter", None, 0, 418, 720, 62, None),
    ("CheckBox", "chkKeepOpen", "fraFooter", 14, 20, 220, 22, ""),
    ("CommandButton", "btnClose", "fraFooter", 400, 15, 74, 32, ""),
    ("CommandButton", "btnInsertValue", "fraFooter", 480, 15, 104, 32, ""),
    ("CommandButton", "btnInsert", "fraFooter", 590, 15, 116, 32, ""),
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
