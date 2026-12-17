"""从 VBA 源码生成 EGASP 表格加载项。"""

import argparse
import runpy
import shutil
import struct
import sys
import xml.etree.ElementTree as ET
from importlib.metadata import version as installed_version
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from uuid import UUID
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.python_runtime import PYTHON_DLL  # noqa: E402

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
FORM_WIDTH = 480
FORM_HEIGHT = 520
# 窗体 VB_Base 的两个固定 GUID：pyopenvba 默认用 uuid4 生成，会破坏整包
# 字节可复现性；这里钉死为常量，保证同一源码重复构建产物一致。
FORM_BASE_GUID = "{5B9D6A82-8F91-11CE-9DE3-00AA004BB851}"
FORM_INSTANCE_GUID = "{7C3F1A20-2B4D-4E6A-9C11-88A1B2C3D4E5}"

# 性质卡片按 2 列 × 5 行排列，每行一对语义相关物性：
# 密度/比热、导热系数/粘度、比焓/熵、冰点/沸点、体积分数/质量分数。
PROPERTY_CODES = ("rho", "cp", "k", "mu", "h", "s", "tf", "tb", "vf", "mf")

# (kind, name, container, left, top, width, height, caption-or-value)
_GROUP_HEAD_CONTROLS = (
    ("Frame", "fraBanner", None, 0, 0, 480, 44, None),
    ("Image", "imgLogo", "fraBanner", 10, 3, 32, 32, None),
    ("Label", "lblBrand", "fraBanner", 50, 10, 196, 18, ""),
    ("Label", "lblUnitSys", "fraBanner", 254, 11, 48, 16, ""),
    ("ComboBox", "cboUnitSys", "fraBanner", 308, 9, 114, 20, None),
    ("CommandButton", "btnLang", "fraBanner", 430, 9, 42, 20, "EN"),
    ("Label", "lblHeaderLine", None, 0, 43, 480, 1, ""),
    ("Frame", "fraGroup", None, 4, 50, 250, 260, None),
    ("Label", "lblGroupTitle", "fraGroup", 6, 4, 100, 14, ""),
    ("Label", "lblGroupHint", "fraGroup", 130, 5, 112, 14, ""),
    ("Label", "lblGroup", "fraGroup", 6, 23, 28, 16, ""),
    ("ComboBox", "cboGroup", "fraGroup", 36, 20, 82, 20, None),
    ("CommandButton", "btnSaveGroup", "fraGroup", 121, 20, 40, 20, ""),
    ("CommandButton", "btnDeleteGroup", "fraGroup", 163, 20, 28, 20, ""),
    ("CommandButton", "btnSelectAll", "fraGroup", 193, 20, 24, 20, ""),
    ("CommandButton", "btnReset", "fraGroup", 219, 20, 24, 20, ""),
)


def _property_card_controls() -> tuple[tuple[object, ...], ...]:
    controls: list[tuple[object, ...]] = []
    card_width = (250 - 8 - 4) // 2
    for index, code in enumerate(PROPERTY_CODES):
        column = index % 2
        row = index // 2
        left = 4 + column * (card_width + 4)
        top = 54 + row * 40
        controls.extend(
            [
                ("Label", f"lblPropCard{index}", "fraGroup", left, top, card_width, 32, ""),
                ("CheckBox", f"chkProp{index}", "fraGroup", left + 3, top + 9, 14, 14, ""),
                ("Label", f"lblPropName{index}", "fraGroup", left + 20, top + 1, card_width - 24, 14, code),
                ("Label", f"lblPropCode{index}", "fraGroup", left + 20, top + 16, card_width - 24, 13, code),
            ]
        )
    return tuple(controls)


FORM_CONTROLS = (
    _GROUP_HEAD_CONTROLS
    + _property_card_controls()
    + (
        ("Frame", "fraInput", None, 258, 50, 206, 260, None),
        ("Label", "lblInputTitle", "fraInput", 6, 4, 200, 14, ""),
        ("Label", "lblBasis", "fraInput", 6, 23, 46, 16, ""),
        ("ComboBox", "cboBasis", "fraInput", 52, 20, 72, 20, None),
        ("CheckBox", "chkCellBasis", "fraInput", 130, 20, 68, 20, ""),
        ("TextBox", "txtBasis", "fraInput", 52, 60, 104, 20, ""),
        ("CommandButton", "btnPickBasis", "fraInput", 160, 60, 38, 20, ""),
        ("Label", "lblConc", "fraInput", 6, 67, 46, 16, ""),
        ("TextBox", "txtConc", "fraInput", 52, 63, 104, 20, "0.5"),
        ("CommandButton", "btnPickConc", "fraInput", 160, 63, 38, 20, ""),
        ("Label", "lblTemp", "fraInput", 6, 119, 46, 16, ""),
        ("TextBox", "txtTemp", "fraInput", 52, 115, 58, 20, "25"),
        ("ComboBox", "cboUnit", "fraInput", 114, 115, 42, 20, None),
        ("CommandButton", "btnPickTemp", "fraInput", 160, 115, 38, 20, ""),
        ("Label", "lblTarget", "fraInput", 6, 171, 46, 16, ""),
        ("TextBox", "txtTarget", "fraInput", 52, 167, 104, 20, ""),
        ("CommandButton", "btnPickTarget", "fraInput", 160, 167, 38, 20, ""),
        ("CheckBox", "chkAbsolute", "fraInput", 52, 219, 146, 18, ""),
        ("Frame", "fraPreview", None, 4, 314, 472, 129, None),
        ("Label", "lblPreviewTitle", "fraPreview", 8, 3, 70, 14, ""),
        ("Label", "lblPreviewName", "fraPreview", 80, 3, 104, 14, ""),
        ("Label", "lblResultValue", "fraPreview", 8, 42, 110, 28, ""),
        ("Label", "lblResultUnit", "fraPreview", 122, 50, 62, 16, ""),
        ("Label", "lblDivider", "fraPreview", 190, 18, 1, 75, ""),
        ("Label", "lblFormulaTitle", "fraPreview", 198, 3, 266, 14, ""),
        ("TextBox", "txtPreview", "fraPreview", 198, 18, 266, 75, ""),
        ("Label", "lblBatchSep", "fraPreview", 8, 97, 456, 1, ""),
        ("Label", "lblLayout", "fraPreview", 8, 104, 50, 14, ""),
        ("ComboBox", "cboLayout", "fraPreview", 62, 101, 110, 20, None),
        ("CheckBox", "chkIncludeHeader", "fraPreview", 178, 101, 88, 20, ""),
        ("Label", "lblBatchHint", "fraPreview", 274, 104, 190, 14, ""),
        ("Frame", "fraFooter", None, 0, 447, 480, 44, None),
        ("CheckBox", "chkKeepOpen", "fraFooter", 8, 13, 214, 18, ""),
        ("CommandButton", "btnClose", "fraFooter", 230, 10, 58, 24, ""),
        ("CommandButton", "btnInsertValue", "fraFooter", 293, 10, 86, 24, ""),
        ("CommandButton", "btnInsert", "fraFooter", 384, 10, 88, 24, ""),
    )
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


def _ole_color(red: int, green: int, blue: int) -> int:
    """VBA RGB() 的 OLE_COLOR 整数表示。"""
    return red | (green << 8) | (blue << 16)


WINDOW_BG = _ole_color(245, 246, 248)
WHITE = _ole_color(255, 255, 255)
TEXT = _ole_color(17, 24, 31)
MUTED = _ole_color(52, 61, 71)
BORDER = _ole_color(200, 209, 218)
RESULT = _ole_color(11, 59, 66)
PRIMARY = _ole_color(23, 107, 102)
BODY_FONT = "Segoe UI"
BOLD_LABELS = frozenset({"lblBrand", "lblGroupTitle", "lblInputTitle", "lblPreviewTitle", "lblResultValue"})
SEPARATOR_LABELS = frozenset({"lblHeaderLine", "lblDivider", "lblBatchSep"})
MUTED_LABELS = frozenset(
    {
        "lblUnitSys",
        "lblGroupHint",
        "lblLayout",
        "lblPreviewName",
        "lblFormulaTitle",
        "lblBatchHint",
        "lblResultUnit",
    }
)


def _style_design_control(control, kind: str, name: str) -> None:
    """把静态配色、边框与字体烘焙到控件设计属性，运行时不再逐控件重写。"""
    if kind == "Frame":
        control.set_property("Caption", "")
        control.set_property("BackColor", WHITE)
        control.set_property("SpecialEffect", 0)
        if name == "fraBanner":
            control.set_property("BorderStyle", 0)
        else:
            control.set_property("BorderStyle", 1)
            control.set_property("BorderColor", BORDER)
        return
    if kind == "Image":
        control.set_property("BackColor", WHITE)
        control.set_property("BorderStyle", 0)
        control.set_property("PictureSizeMode", 3)
        control.set_property("SpecialEffect", 0)
        return
    if kind == "Label":
        if name.startswith("lblPropCard"):
            control.set_property("BackColor", WHITE)
            control.set_property("BorderStyle", 1)
            control.set_property("BorderColor", BORDER)
            control.set_property("SpecialEffect", 0)
            control.set_font(BODY_FONT, 9)
            return
        if name in SEPARATOR_LABELS:
            control.set_property("BackColor", BORDER)
            control.set_property("BorderStyle", 0)
            control.set_property("SpecialEffect", 0)
            return
        if name.startswith("lblPropName"):
            control.set_property("ForeColor", TEXT)
            control.set_property("SpecialEffect", 0)
            control.set_font(BODY_FONT, 9, bold=True)
            return
        if name in BOLD_LABELS:
            size, bold = (20 if name == "lblResultValue" else 10.5 if name == "lblBrand" else 9.5), True
        elif name in MUTED_LABELS:
            size, bold = (9.5 if name == "lblResultUnit" else 8.5), False
        elif name.startswith("lblPropCode"):
            size, bold = 8.5, False
        else:
            size, bold = 9, False
        control.set_property(
            "ForeColor",
            RESULT
            if name == "lblResultValue"
            else MUTED
            if name in MUTED_LABELS or name.startswith("lblPropCode")
            else TEXT,
        )
        control.set_property("SpecialEffect", 0)
        control.set_font(BODY_FONT, size, bold=bold)
        return
    if kind == "CommandButton":
        if name == "btnInsert":
            back, fore, size, bold = PRIMARY, WHITE, 9, True
        elif name in ("btnLang", "btnClose"):
            back, fore, size, bold = WHITE, MUTED, 9, False
        else:
            back, fore, size, bold = WHITE, TEXT, 9, False
        control.set_property("BackColor", back)
        control.set_property("ForeColor", fore)
        control.set_font(BODY_FONT, size, bold=bold)
        return
    if kind == "CheckBox":
        control.set_property("ForeColor", TEXT)
        control.set_font(BODY_FONT, 9)
        return
    if kind in ("TextBox", "ComboBox"):
        control.set_property("BackColor", WHITE)
        control.set_property("ForeColor", TEXT)
        control.set_property("BorderStyle", 1)
        control.set_property("BorderColor", BORDER)
        control.set_property("SpecialEffect", 0)
        if name == "txtPreview":
            control.set_font("Consolas", 9)
        else:
            control.set_font(BODY_FONT, 9)
        return


def _apply_design_tab_order(form) -> None:
    """把键盘 Tab 顺序写进设计时属性，避免打开窗体时逐个写 TabIndex。"""
    order = {
        "fraBanner": 0,
        "fraGroup": 1,
        "fraInput": 2,
        "fraPreview": 3,
        "fraFooter": 4,
        "lblHeaderLine": 5,
        "cboUnitSys": 0,
        "btnLang": 1,
        "lblBrand": 2,
        "lblUnitSys": 3,
        "imgLogo": 4,
        "cboGroup": 0,
        "btnSaveGroup": 1,
        "btnDeleteGroup": 2,
        "btnSelectAll": 3,
        "btnReset": 4,
        "cboBasis": 0,
        "chkCellBasis": 1,
        "txtBasis": 2,
        "btnPickBasis": 3,
        "txtConc": 4,
        "btnPickConc": 5,
        "txtTemp": 6,
        "cboUnit": 7,
        "btnPickTemp": 8,
        "txtTarget": 9,
        "btnPickTarget": 10,
        "chkAbsolute": 11,
        "lblInputTitle": 12,
        "lblBasis": 13,
        "lblConc": 14,
        "lblTemp": 15,
        "lblTarget": 16,
        "cboLayout": 0,
        "chkIncludeHeader": 1,
        "txtPreview": 2,
        "lblPreviewTitle": 3,
        "lblPreviewName": 4,
        "lblResultValue": 5,
        "lblResultUnit": 6,
        "lblDivider": 7,
        "lblFormulaTitle": 8,
        "lblBatchSep": 9,
        "lblLayout": 10,
        "lblBatchHint": 11,
        "chkKeepOpen": 0,
        "btnClose": 1,
        "btnInsertValue": 2,
        "btnInsert": 3,
    }
    for index in range(10):
        order[f"lblPropCard{index}"] = 5 + index
        order[f"chkProp{index}"] = 15 + index
        order[f"lblPropName{index}"] = 25 + index
        order[f"lblPropCode{index}"] = 35 + index
    order["lblGroupTitle"] = 45
    order["lblGroupHint"] = 46
    order["lblGroup"] = 47
    control_by_name = {control.name: control for control in form.walk()}
    for level in form._levels:
        for site in level.stream.sites:
            tab_index = order.get(site.name)
            if tab_index is None:
                continue
            site.values["TabIndex"] = tab_index
            control_by_name[site.name].tab_index = tab_index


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
    form.set_property("BackColor", WINDOW_BG)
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
        elif text is not None:
            control.set_property("Caption" if kind in CAPTIONED_KINDS else "Value", text)
        _style_design_control(control, kind, name)
    _apply_design_tab_order(form)
    workbook.set_module(FORM_NAME, (ADDIN_SOURCE / "frmEGASPQuery.bas").read_text(encoding="ascii"))


def check_query_panel(workbook) -> None:
    """Fail the build when the query panel or its entry point went missing."""
    native = workbook.get_module("EGASP_Native")
    if "EGASP_OpenQueryPanel" not in native:
        raise ValueError("自检未通过：EGASP_Native 缺少 EGASP_OpenQueryPanel")
    if "__EGASP_PYTHON_DLL__" in native or PYTHON_DLL not in native:
        raise ValueError("自检未通过：EGASP_Native 的 Python 运行时 DLL 名未按 .python-version 注入")
    if "EGASP_BuildFormula" in native:
        raise ValueError("自检未通过：公式辅助函数未隔离到 EGASP_QueryHelpers")
    helpers = workbook.get_module(HELPERS_MODULE)
    if "Option Private Module" not in helpers:
        raise ValueError("自检未通过：EGASP_QueryHelpers 缺少 Option Private Module")
    for symbol in (
        "EGASP_BuildFormula",
        "EGASP_ParseFormula",
        "EGASP_NormalizeNumber",
        "EGASP_GroupPersistSave",
        "EGASP_GroupPersistRead",
        "EGASP_GroupPersistDelete",
    ):
        if symbol not in helpers:
            raise ValueError(f"自检未通过：EGASP_QueryHelpers 缺少 {symbol}")
    if "ForTest" in helpers or "SelfTest" in helpers:
        raise ValueError("自检未通过：EGASP_QueryHelpers 不应包含测试钩子")
    code = workbook.get_module(FORM_NAME)
    if "Attribute VB_Name" not in code:
        raise ValueError("自检未通过：窗体代码丢失 Attribute VB_* 头部")
    if "UserForm_Initialize" not in code:
        raise ValueError("自检未通过：窗体代码未写入初始化事件")
    if "ForTest" in code or "SelfTest" in code:
        raise ValueError("自检未通过：窗体代码不应包含测试钩子")
    for symbol in (
        "InsertBatch",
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
            native_source = (ADDIN_SOURCE / "EGASP_Native.bas").read_text(encoding="ascii")
            if native_source.count("__EGASP_PYTHON_DLL__") != 1:
                raise ValueError("EGASP_Native.bas 必须只包含一个 __EGASP_PYTHON_DLL__ 占位符")
            native_source = native_source.replace("__EGASP_PYTHON_DLL__", PYTHON_DLL)
            workbook.set_module("EGASP_Native", native_source)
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
