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
        helpers = workbook.get_module("EGASP_QueryHelpers")
        assert "Option Private Module" in helpers
        assert "Optional ByRef unitSystem As String" in helpers
        assert 'EGASP_ParseFormulaReport("=EGASP(""rho"",""vf"",0.5,(77-32)*5/9)*0.0624279606")' in helpers
        assert 'EGASP_ParseFormulaReport("=EGASP(""cp"",""vf"",0.5,25)/1000")' in helpers
        for symbol in (
            "EGASP_BuildFormula",
            "EGASP_ParseFormula",
            "EGASP_NormalizeNumber",
            "EGASP_QueryPanelSelfTest",
            "EGASP_BatchPreviewForTest",
            "EGASP_BatchInsertForTest",
            "EGASP_GroupPersistSave",
            "EGASP_GroupPersistRead",
            "EGASP_GroupPersistDelete",
            "EGASP_GroupKeyForTest",
            "EGASP_InputStateForTest",
            "EGASP_SingleSelectForTest",
            "EGASP_SinglePreviewForTest",
            "EGASP_GroupComboForTest",
            "EGASP_GroupSelectionForTest",
            "EGASP_LanguageForTest",
            "EGASP_ThemeForTest",
            "EGASP_ThemeErrorForTest",
            "EGASP_InitErrorForTest",
            "EGASP_LogoForTest",
            "EGASP_InputLayoutForTest",
            "EGASP_CardStateForTest",
            "EGASP_BasisComboForTest",
            "EGASP_BasisRowForTest",
            "EGASP_BatchHeadersForTest",
            "EGASP_TabOrderForTest",
            "EGASP_BuildFormulaWithSystem",
            "EGASP_UnitSystemPreviewForTest",
            "EGASP_UnitSystemInfoForTest",
            "EGASP_UnitSystemTempForTest",
            "EGASP_BatchUnitHeadersForTest",
            "EGASP_UnitSystemLabelsForTest",
            "EGASP_LayoutAuditForTest",
            "EGASP_SaveWindowSizeForTest",
            "EGASP_WindowSizeForTest",
            "EGASP_ResetWindowSizeForTest",
            "EGASP_StyleAuditForTest",
            "EGASP_StyleDetailForTest",
            "EGASP_GeometryForTest",
            "EGASP_TextFitForTest",
            "EGASP_ColorDetailForTest",
        ):
            assert symbol in helpers
        code = workbook.get_module("frmEGASPQuery")
        assert code.startswith('Attribute VB_Name = "frmEGASPQuery"')
        assert "UserForm_Initialize" in code
        assert "mUnitSystem = UnitSystemCode(unitSystem)" in code
        for symbol in (
            "ExecutePendingPick",
            "ApplyPickedRange",
            "RequestClose",
            "InsertFormulaForTest",
            "InsertBatch",
            "SaveGroupForTest",
            "SelectPropertiesForTest",
            "ApplyTheme",
            "ApplyLogo",
            "LogoDiagForTest",
            "LayoutInputRows",
            "UpdatePropertyCards",
            "ResultUnitFromInputs",
            "BasisRowForTest",
            "SetUnitSystemForTest",
            "UnitSystemForTest",
            "UnitSystemLabelsForTest",
            "ApplyResizableFrame",
            "ApplyLayout",
            "UserForm_Activate",
            "UserForm_Resize",
            "SaveWindowSize",
            "RestoreWindowSize",
            "LayoutAuditForTest",
            "WindowSizeForTest",
            "SetWindowSizeForTest",
            "StyleAuditForTest",
            "StyleDetailForTest",
            "GeometryForTest",
            "AuditFonts",
            "TextFitForTest",
            "AuditTextFit",
            "ColorDetailForTest",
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
        # Every card row shares the computed column lefts, and the layout audit
        # filters by the MSForms Parent reference instead of the VB6 Container.
        assert "Set card = PropCard(row * 2 + column)" in code
        assert "card.Left = 4 + column * (cardWidth + cardGap)" in code
        assert "card.Top = 54 + row * 40" in code
        assert "ctrl.Parent Is parent" in code
        # Font weight is written explicitly: MSForms keeps Weight 700 when
        # Font.Bold is cleared through automation.
        assert "ctrl.Font.Weight = IIf(bold, 700, 400)" in code
        assert "ctrl.Font.Weight = 400" in code
        assert "Font.Bold" not in code
        assert '"width_v3"' in code and '"height_v3"' in code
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
        assert len(xlam.FORM_CONTROLS) == 92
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
        assert form.control("fraGroup").get("BorderColor") == xlam.BORDER
        assert form.control("txtConc").get("BorderColor") == xlam.BORDER
        assert form.control("btnInsert").get("BackColor") == xlam.PRIMARY
        assert form.control("lblResultValue").get("ForeColor") == xlam.RESULT
        assert form.control("cboBasis").tab_index == 0
        assert form.control("chkCellBasis").tab_index == 1
        assert form.control("lblPropCard0").tab_index == 5
        assert form.control("chkProp0").tab_index == 15
        assert form.control("lblPropCard9").tab_index == 14
        assert form.control("chkProp9").tab_index == 24
        assert form.control("btnInsert").tab_index == 3
