"""防止写入版本时丢失 Excel 核心属性中使用的命名空间，并约束 ZIP 时间戳。"""

import hashlib
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

spec = spec_from_file_location(
    "spreadsheet_xlam", Path(__file__).resolve().parents[2] / "tools/build/spreadsheet_xlam.py"
)
xlam = module_from_spec(spec)
spec.loader.exec_module(xlam)

ROOT = Path(__file__).resolve().parents[2]
ADDIN = ROOT / "addin"


def test_xlam_core_properties_preserve_date_type(tmp_path):
    output = tmp_path / "EGASP.xlam"
    with ZipFile(output, "w") as bundle:
        bundle.writestr(
            "docProps/core.xml",
            """
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
 xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
 <dcterms:created xsi:type="dcterms:W3CDTF">2026-08-02T06:19:41Z</dcterms:created>
</cp:coreProperties>
""",
        )
    xlam.add_ribbon(output, "0.3.4")
    with ZipFile(output) as bundle:
        data = bundle.read("docProps/core.xml")
        assert b'xmlns:dcterms="http://purl.org/dc/terms/"' in data
        assert b'<dcterms:created xsi:type="dcterms:W3CDTF">' in data
        assert b"EGASP build 0.3.4" in data


def test_add_ribbon_is_byte_reproducible(tmp_path):
    source = tmp_path / "EGASP.xlam"
    with ZipFile(source, "w") as bundle:
        bundle.writestr(
            "docProps/core.xml",
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            '<dcterms:created xsi:type="dcterms:W3CDTF">2026-08-02T06:19:41Z</dcterms:created>'
            "</cp:coreProperties>",
        )
    first = tmp_path / "first.xlam"
    second = tmp_path / "second.xlam"
    first.write_bytes(source.read_bytes())
    second.write_bytes(source.read_bytes())

    xlam.add_ribbon(first, "0.4.2")
    xlam.add_ribbon(second, "0.4.2")

    assert hashlib.sha256(first.read_bytes()).hexdigest() == hashlib.sha256(second.read_bytes()).hexdigest()
    with ZipFile(first) as bundle:
        assert "customUI/customUI14.xml" in bundle.namelist()
        assert all(info.date_time == xlam.FIXED_ZIP_TIME for info in bundle.infolist())


def test_add_ribbon_does_not_touch_existing_same_name_zip(tmp_path):
    neighbor = tmp_path / "EGASP.zip"
    neighbor.write_bytes(b"keep me")
    source = tmp_path / "source.xlam"
    with ZipFile(source, "w") as bundle:
        bundle.writestr(
            "docProps/core.xml",
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"/>',
        )
    xlam.add_ribbon(source, "0.3.4")
    assert neighbor.read_bytes() == b"keep me"
    assert not (tmp_path / "source.zip").exists()


def test_build_xlam_is_byte_reproducible(tmp_path):
    hashes = []
    for index in range(2):
        output = tmp_path / str(index) / "EGASP.xlam"
        output.parent.mkdir()
        xlam.build_xlam(output)
        hashes.append(hashlib.sha256(output.read_bytes()).hexdigest())

    assert hashes[0] == hashes[1]
    with ZipFile(tmp_path / "0" / "EGASP.xlam") as bundle:
        assert "customUI/customUI14.xml" in bundle.namelist()
        assert "xl/vbaProject.bin" in bundle.namelist()


def test_vba_sources_stay_pure_ascii() -> None:
    sources = sorted(ADDIN.glob("*.bas"))
    assert {path.name for path in sources} >= {"EGASP_Native.bas", "EGASP_QueryHelpers.bas", "frmEGASPQuery.bas"}
    for path in sources:
        assert all(byte < 0x80 for byte in path.read_bytes()), f"{path.name} contains non-ASCII bytes"
        path.read_text(encoding="ascii")


def test_build_xlam_writes_crlf_module_sources(tmp_path) -> None:
    from pyopenvba import ExcelFile

    output = tmp_path / "EGASP.xlam"
    xlam.build_xlam(output)

    with ExcelFile(output) as workbook:
        for name in (
            "ThisWorkbook",
            "EGASP_Native",
            "EGASP_Contract",
            "EGASP_PanelText",
            "EGASP_QueryHelpers",
            "frmEGASPQuery",
        ):
            source = workbook.get_module(name)
            assert "\n" in source, name
            assert source.count("\n") == source.count("\r\n"), f"{name} 存在裸 LF 换行"
            assert "\r" not in source.replace("\r\n", ""), f"{name} 存在裸 CR 换行"


def test_vba_source_text_normalizes_newlines() -> None:
    assert xlam.vba_source_text("a\nb\rc\r\nd") == "a\r\nb\r\nc\r\nd"


def test_ribbon_declares_query_panel() -> None:
    tree = ElementTree.parse(ADDIN / "customUI.xml")
    buttons = {
        button.get("onAction"): button
        for button in tree.iter("{http://schemas.microsoft.com/office/2009/07/customui}button")
    }
    assert "EGASP_HelpRibbon" in buttons
    assert buttons["EGASP_OpenQueryPanel"].get("id") == "EGASP_InsertFormula"


def test_build_xlam_embeds_query_panel(tmp_path) -> None:
    from pyopenvba import ExcelFile

    output = tmp_path / "EGASP.xlam"
    xlam.build_xlam(output)

    with ZipFile(output) as bundle:
        ribbon = bundle.read("customUI/customUI14.xml").decode("utf-8")
    assert 'id="EGASP_QueryGroup"' in ribbon
    assert 'onAction="EGASP_OpenQueryPanel"' in ribbon

    with ExcelFile(output) as workbook:
        native = workbook.get_module("EGASP_Native")
        assert "EGASP_OpenQueryPanel" in native
        assert "EGASP_BuildFormula" not in native
        assert "Load frmEGASPQuery" in native and "frmEGASPQuery.ExecutePendingPick" in native
        assert "If frmEGASPQuery.Visible Then frmEGASPQuery.Hide" in native
        this_workbook = workbook.get_module("ThisWorkbook")
        assert "Workbook_Open" in this_workbook
        assert "MacroOptions" in this_workbook and "ArgumentDescriptions" in this_workbook
        helpers = workbook.get_module("EGASP_QueryHelpers")
        assert "Option Private Module" in helpers
        assert "Optional ByRef unitSystem As String" in helpers
        assert "ForTest" not in helpers and "SelfTest" not in helpers
        assert "GroupPersist" not in helpers
        for symbol in (
            "EGASP_BuildFormula",
            "EGASP_ParseFormula",
            "EGASP_NormalizeNumber",
            "EGASP_BuildFormulaWithSystem",
        ):
            assert symbol in helpers
        code = workbook.get_module("frmEGASPQuery")
        assert code.startswith('Attribute VB_Name = "frmEGASPQuery"')
        assert "UserForm_Initialize" in code
        assert "mUnitSystem = UnitSystemCode(unitSystem)" in code
        assert "ForTest" not in code and "SelfTest" not in code
        for symbol in (
            "ExecutePendingPick",
            "ApplyPickedRange",
            "RequestClose",
            "InsertBatch",
            "ApplyTheme",
            "ApplyLogo",
            "LayoutInputRows",
            "SyncButtonLabels",
            "SetButtonEnabled",
            "HandleShortcutKey",
            "txtConc_KeyDown",
            "cboUnitSys_KeyDown",
            "cboGroup_KeyDown",
            "cboBasis_KeyDown",
            "chkCellBasis_KeyDown",
            "cboUnit_KeyDown",
            "chkAbsolute_KeyDown",
            "cboLayout_KeyDown",
            "chkIncludeHeader_KeyDown",
            "chkKeepOpen_KeyDown",
            "chkProp0_KeyDown",
            "chkProp9_KeyDown",
            "UpdatePropertyCards",
            "ResultUnitFromInputs",
            "ApplyResizableFrame",
            "ApplyLayout",
            "UserForm_Activate",
            "UserForm_Resize",
            "SaveWindowSize",
            "RestoreWindowSize",
            "CenterBeforeWpsAutoShow",
            "BrandLeft",
            "LayoutBanner",
            "LayoutGroup",
            "LayoutInput",
            "LayoutPreview",
            "LayoutFooter",
            "chkProp0",
            "imgLogo",
            "lblUnitSys",
            "cboUnitSys",
            "cboGroup",
            "cboLayout",
            "chkIncludeHeader",
        ):
            assert symbol in code
        assert all(ord(character) < 128 for character in code)
        # 运行期自检与文本宽/字体审计代码没有调用点，已整体删除，改由构建自检约束。
        for dead in (
            "AuditContainer",
            "AuditTextFit",
            "AuditFonts",
            "RectsOverlap",
            "InContainer",
            "IsButtonLabelPair",
            "MeasureLabelWidth",
            "MeasureButtonWidth",
            "FontInfo",
        ):
            assert dead not in code
        # 卡片行共享按列计算的 Left/Width；Top/Height 由设计期属性烘焙。
        assert "Set card = PropCard(row * EGASP_CARD_COLUMNS + column)" in code
        assert "For row = 0 To EGASP_CARD_ROWS - 1" in code
        assert "cardGap = EGASP_CARD_GAP" in code
        assert "card.Left = EGASP_CARD_LEFT + column * (cardWidth + cardGap)" in code
        assert "card.Width = cardWidth - EGASP_CARD_TEXT_INSET - EGASP_CARD_TEXT_PAD" in code
        assert "card.Width = cardWidth" in code
        assert "card.Top" not in code
        # 固定尺寸回收到设计期，运行期不再重复写入。
        for fixed_assignment in (
            "fraBanner.Height = 52",
            "fraGroup.Top = 56",
            "fraGroup.Height = 254",
            "fraInput.Top = 56",
            "fraInput.Height = 254",
            "fraPreview.Top = 314",
            "fraFooter.Height = 44",
            "btnLang.Width = 42",
            "imgLogo.Left = 8",
            "cboLayout.Width = 110",
        ):
            assert fixed_assignment not in code
        assert "LayoutBanner widthValue" in code
        assert "LayoutGroup groupWidth" in code
        assert "LayoutInput groupWidth, inputWidth" in code
        assert "LayoutPreview widthValue, heightValue" in code
        assert "LayoutFooter widthValue, heightValue" in code
        # 按钮文字层高度取设计期属性，不再在 VBA 里重复写 14。
        assert "textHeight = 14" not in code
        assert "textCtrl.Top = btn.Top + (btn.Height - textCtrl.Height) / 2" in code
        # 面板文案表已移入生成的 EGASP_PanelText 模块。
        assert "Private Function Zh(" not in code
        assert "Private Function En(" not in code
        assert "EGASP_TextZh(key)" in code and "EGASP_TextEn(key)" in code
        text_module = workbook.get_module("EGASP_PanelText")
        assert "Option Private Module" in text_module
        assert "Public Function EGASP_TextZh" in text_module
        assert "Public Function EGASP_TextEn" in text_module
        assert all(ord(character) < 128 for character in text_module)
        assert "PanelText = EGASP_TextZh(key)" in helpers
        assert "ChrW$" not in helpers
        # Font weight is written explicitly: MSForms keeps Weight 700 when
        # Font.Bold is cleared through automation.
        assert "ctrl.Font.Weight = IIf(bold, 700, 400)" in code
        assert "ctrl.Font.Weight = 400" in code
        assert "Font.Bold" not in code
        assert '"width_v3"' in code and '"height_v3"' in code
        assert "btnInsertText.Caption" in code
        assert "SyncButtonLabels" in code
        # 按钮文字层使用显式配对，不依赖 Frame.Controls(name) 运行时查找，
        # 避免调整窗体尺寸时文字层没有跟随按钮底板移动。
        for button_name in xlam.BUTTON_NAMES:
            assert f"SyncButtonPair {button_name}, {button_name}Text" in code
        assert 'container.Controls(controlName & "Text")' not in code
        assert 'Controls(btn.Name & "Text")' not in code
        assert "SetButtonEnabled btnPickTemp, btnPickTempText, needTemp" in code
        assert "SetButtonEnabled btnPickBasis, btnPickBasisText, useCell" in code
        # 展开单元格引用时应隐藏基准下拉框，避免禁用按钮和引用输入框同时出现。
        assert "cboBasis.Visible = Not expanded" in code
        # 不要用 Array(Me, ...) 包裹窗体自身与 Frame 控件再遍历；Excel 运行时会跳过整个循环，
        # 导致按钮文字居中和字体族设置静默失效。
        assert "Array(Me," not in code
        assert "ApplyThemeToContainer Me" in code
        assert "ApplyFontToContainer Me, bodyFont" in code
        # Excel VBA 的 UserForm 没有 KeyPreview；Label 也没有 VBA 侧 TabIndex，
        # 这两类成员若直接写入会触发编译错误。
        assert "KeyPreview" not in code
        for button_name in xlam.BUTTON_NAMES:
            assert f"{button_name}.TabIndex" not in code
        assert "RGB(17, 24, 31)" in code and "RGB(52, 61, 71)" in code
        assert "RGB(11, 59, 66)" in code and "RGB(200, 209, 218)" in code
        assert "RGB(32, 38, 46)" not in code and "RGB(83, 94, 107)" not in code
        assert "RGB(18, 69, 77)" not in code and "RGB(220, 226, 232)" not in code

        assert xlam.FORM_WIDTH == 480
        assert xlam.FORM_HEIGHT == 520
        # The logo is embedded in the .xlam; no external BMP is shipped beside it.
        assert not (tmp_path / "egasp-logo.bmp").exists()
        data = (ADDIN / "egasp-logo.bmp").read_bytes()
        assert data[:2] == b"BM"
        width, height = int.from_bytes(data[18:22], "little"), int.from_bytes(data[22:26], "little")
        assert (width, height) == (120, 120)
        assert int.from_bytes(data[28:30], "little") == 24
        # The 1x1 pixel at the top-left of the 24-bit BMP is the white base.
        assert data[54:57] == b"\xff\xff\xff"

        forms = {form.name: form for form in workbook.forms()}
        form = forms["frmEGASPQuery"]
        record = form.control("imgLogo").record
        assert record.mask & (1 << xlam.IMAGE_PICTURE_BIT)
        assert record.values["Picture"] == 0xFFFF
        embedded = record.pictures["Picture"]
        assert embedded[:16] == xlam.STD_PICTURE_GUID
        preamble, size = int.from_bytes(embedded[16:20], "little"), int.from_bytes(embedded[20:24], "little")
        assert preamble == xlam.PICTURE_PREAMBLE
        assert size == len(data)
        assert embedded[24:] == data
        controls = {control.name for control in form.walk()}
        assert set(xlam.FORM_CONTROL_NAMES) <= controls
        assert {
            "fraBanner",
            "imgLogo",
            "lblBrand",
            "lblUnitSys",
            "cboUnitSys",
            "lblHeaderLine",
            "fraGroup",
            "fraInput",
            "fraPreview",
            "fraFooter",
            "lblResultValue",
            "lblResultUnit",
            "cboGroup",
            "cboLayout",
            "chkIncludeHeader",
            "btnSaveGroup",
            "btnDeleteGroup",
            "btnSelectAll",
            "btnReset",
        } <= controls
        assert {f"lblPropCard{index}" for index in range(10)} <= controls
        assert {f"fraProp{index}" for index in range(10)}.isdisjoint(controls)
        assert {f"chkProp{index}" for index in range(10)} <= controls
        assert {f"lblPropName{index}" for index in range(10)} <= controls
        assert {f"lblPropCode{index}" for index in range(10)} <= controls
        for index in range(10):
            assert form.control(f"lblPropCard{index}").kind == "MSForms.Label"
            assert form.control(f"lblPropCard{index}").get("Caption") in (None, "")
        assert "lblPropName9" in controls and "chkProp9" in controls
        assert len(xlam.FORM_CONTROLS) == 104
        for button_name in xlam.BUTTON_NAMES:
            assert f"{button_name}Text" in controls
            assert form.control(button_name).kind == "MSForms.Label"
            assert form.control(f"{button_name}Text").kind == "MSForms.Label"
            assert form.control(button_name).get("Caption") in (None, "")
        # MSForms.CommandButton 始终带系统 3D 斜面，所有按钮都改为扁平 Label 组合。
        assert all(control.kind != "MSForms.CommandButton" for control in form.walk())
        # 透明位写入设计属性：普通标签与复选框透明，卡片/分隔线/按钮底板保持不透明。
        for control in form.walk():
            if control.kind == "MSForms.Label":
                bits = control.get("VariousPropertyBits") or 0
                opaque = (
                    control.name.startswith("lblPropCard")
                    or control.name in xlam.SEPARATOR_LABELS
                    or (control.name.startswith("btn") and not control.name.endswith("Text"))
                )
                assert bool(bits & 0x8) is opaque, control.name
                assert not (bits & 0x00800000), control.name
            elif control.kind == "MSForms.CheckBox":
                assert control.get("VariousPropertyBits") == xlam.CHECKBOX_TRANSPARENT_VPB
        assert xlam.LABEL_TRANSPARENT_VPB == 0x13
        assert xlam.LABEL_OPAQUE_VPB == 0x1B
        # 按钮文字层居中与品牌字号直接烘焙进 TextProps，不依赖运行时重写。
        assert form.control("btnInsertText").record.text_props.values.get("ParagraphAlign") == 2
        assert form.control("btnLangText").record.text_props.values.get("ParagraphAlign") == 2
        assert form.control("lblGroupHint").record.text_props.values.get("ParagraphAlign") == 3
        assert form.control("lblBrand").record.text_props.values.get("FontHeight") == 240
        assert {
            "cboOut",
            "txtFormula",
            "lblOutInfo",
            "lblLogoFallback",
            "lblSubtitle",
            "lblUnit",
            "lblHint",
        }.isdisjoint(controls)
        assert "MSForms" in {reference.name for reference in workbook.references()}

        # The basis row keeps a 6 pt gap while the "Cell ref" checkbox gets
        # enough room for its Chinese and English captions.
        rows = {row[1]: row for row in xlam.FORM_CONTROLS}
        property_order = [rows[f"lblPropName{index}"][7] for index in range(10)]
        assert property_order == ["rho", "cp", "k", "mu", "h", "s", "tf", "tb", "vf", "mf"]
        # 2 列 × 5 行，每行语义成对排列
        assert rows["lblPropCard0"][3:7] == (4, 54, 119, 32)
        assert rows["lblPropCard1"][3:7] == (127, 54, 119, 32)
        assert rows["lblPropCard9"][3:7] == (127, 214, 119, 32)
        basis, cell = rows["cboBasis"], rows["chkCellBasis"]
        assert basis[3:7] == (52, 20, 72, 20)
        assert cell[3:7] == (130, 20, 68, 20)
        assert cell[3] - (basis[3] + basis[5]) == 6
        # 顶部 Banner 放大 Logo 并把右侧单位/语言控件垂直居中。
        assert rows["fraBanner"][3:7] == (0, 0, 480, 52)
        assert rows["imgLogo"][3:7] == (8, 4, 44, 44)
        assert rows["lblBrand"][3:7] == (58, 14, 190, 22)
        assert rows["lblUnitSys"][3:7] == (254, 18, 48, 16)
        assert rows["cboUnitSys"][3:7] == (308, 16, 114, 20)
        assert rows["btnLang"][3:7] == (430, 16, 42, 20)
        assert rows["lblHeaderLine"][3:7] == (0, 51, 480, 1)
        assert rows["fraGroup"][3:7] == (4, 56, 250, 254)
        assert rows["fraInput"][3:7] == (258, 56, 206, 254)
        # 左栏组行给标签和四个两字按钮留出均匀间隙，下拉框保持可用宽度。
        assert rows["cboGroup"][3:7] == (40, 20, 75, 20)
        assert rows["btnSaveGroup"][3:7] == (119, 20, 34, 20)
        assert rows["btnDeleteGroup"][3:7] == (155, 20, 28, 20)
        assert rows["btnSelectAll"][3:7] == (185, 20, 28, 20)
        assert rows["btnReset"][3:7] == (215, 20, 28, 20)
        # 全宽窗口下按钮文字层在 14 pt 高的透明条内垂直居中。
        assert rows["btnLangText"][3:7] == (430, 19, 42, 14)
        assert rows["btnInsert"][3:7] == (380, 10, 92, 24)
        assert rows["btnInsertText"][3:7] == (380, 15, 92, 14)
        assert rows["btnInsertValue"][3:7] == (282, 10, 92, 24)
        assert rows["btnClose"][3:7] == (218, 10, 58, 24)
        assert rows["chkKeepOpen"][3:7] == (8, 13, 202, 18)
        # 收起单元格引用时右栏四行等距排布（50 pt 步距），绝对引用底边与卡片下沿对齐。
        assert rows["txtConc"][3:7] == (52, 70, 104, 20)
        assert rows["chkAbsolute"][3:7] == (52, 220, 146, 18)

        def himetric(points):
            return round(points * 2540 / 72)

        assert form.control("cboBasis").get("Size").width == himetric(72)
        assert form.control("cboBasis").get("Size").height == himetric(20)
        assert form.control("chkCellBasis").get("Size").width == himetric(68)
        assert form.control("chkCellBasis").get("Size").height == himetric(20)

        # The designer must not persist any visible caption: every string is
        # applied once by UserForm_Initialize, so no stale "EGASP" flashes.
        assert form.get("Caption") in (None, "")
        header = next(line for line in form.designer_source.splitlines() if line.strip().startswith("Caption"))
        assert header.split("=", 1)[1].strip() == '""'
        for name in ("fraBanner", "fraGroup", "fraInput", "fraPreview", "fraFooter", "lblBrand"):
            assert form.control(name).get("Caption") in (None, "")

        # Static styling and tab order are baked into the designer instead of
        # being rewritten control by control every time the panel opens.
        assert form.get("BackColor") == xlam.WINDOW_BG
        assert form.control("fraGroup").get("BackColor") == xlam.WHITE
        # 三大分区卡片使用柔和浅边；普通输入框保留标准边框以明确可编辑性。
        for card_name in ("fraGroup", "fraInput", "fraPreview"):
            assert form.control(card_name).get("BorderColor") == xlam.BORDER_SOFT
        assert form.control("txtConc").get("BorderColor") == xlam.BORDER
        assert form.control("btnInsert").get("BackColor") == xlam.PRIMARY
        assert form.control("btnInsertValue").get("BackColor") == xlam.PRIMARY_SOFT
        assert form.control("btnInsertValue").get("ForeColor") == xlam.PRIMARY
        assert form.control("btnSaveGroup").get("BackColor") == xlam.PRIMARY_SOFT
        for button_name in ("btnDeleteGroup", "btnSelectAll", "btnReset", "btnPickConc"):
            assert form.control(button_name).get("BackColor") == xlam.SURFACE_2
        assert form.control("txtPreview").get("BackColor") == xlam.SURFACE_2
        assert form.control("lblGroupTitle").get("ForeColor") == xlam.PRIMARY
        assert form.control("lblResultValue").get("ForeColor") == xlam.RESULT
        assert form.control("cboBasis").tab_index == 0
        assert form.control("chkCellBasis").tab_index == 1
        assert form.control("lblPropCard0").tab_index == 5
        assert form.control("chkProp0").tab_index == 15
        assert form.control("lblPropCard9").tab_index == 14
        assert form.control("chkProp9").tab_index == 24
        assert form.control("btnInsert").tab_index == 3


def test_fixed_form_guids_restores_original_on_success_and_error():
    import pyopenvba.forms as forms

    before = forms._guid
    with xlam.fixed_form_guids(xlam.FORM_BASE_GUID, xlam.FORM_INSTANCE_GUID):
        assert forms._guid is not before
        assert forms._guid() == xlam.FORM_BASE_GUID
        assert forms._guid() == xlam.FORM_INSTANCE_GUID
    assert forms._guid is before
    try:
        with xlam.fixed_form_guids(xlam.FORM_BASE_GUID, xlam.FORM_INSTANCE_GUID):
            raise RuntimeError("boom")
    except RuntimeError:
        pass
    assert forms._guid is before
