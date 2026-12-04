"""防止写入版本时丢失 Excel 核心属性中使用的命名空间。"""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

spec = spec_from_file_location("spreadsheet_xlam", Path(__file__).resolve().parents[2] / "tools/build/spreadsheet_xlam.py")
xlam = module_from_spec(spec)
spec.loader.exec_module(xlam)

ROOT = Path(__file__).resolve().parents[2]
ADDIN = ROOT / "addin"


def test_xlam_core_properties_preserve_date_type(tmp_path):
    output = tmp_path / "EGASP.xlam"
    with ZipFile(output, "w") as bundle:
        bundle.writestr("docProps/core.xml", """
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
 xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
 <dcterms:created xsi:type="dcterms:W3CDTF">2026-08-02T06:19:41Z</dcterms:created>
</cp:coreProperties>
""")
    xlam.add_ribbon(output, "0.3.4")
    with ZipFile(output) as bundle:
        data = bundle.read("docProps/core.xml")
        assert b'xmlns:dcterms="http://purl.org/dc/terms/"' in data
        assert b'<dcterms:created xsi:type="dcterms:W3CDTF">' in data
        assert b"EGASP build 0.3.4" in data


def test_vba_sources_stay_pure_ascii():
    sources = sorted(ADDIN.glob("*.bas"))
    assert {path.name for path in sources} >= {"EGASP_Native.bas", "EGASP_QueryHelpers.bas", "frmEGASPQuery.bas"}
    for path in sources:
        assert all(byte < 0x80 for byte in path.read_bytes()), f"{path.name} contains non-ASCII bytes"
        path.read_text(encoding="ascii")


def test_ribbon_declares_query_panel():
    tree = ElementTree.parse(ADDIN / "customUI.xml")
    buttons = {
        button.get("onAction"): button
        for button in tree.iter("{http://schemas.microsoft.com/office/2009/07/customui}button")
    }
    assert "EGASP_HelpRibbon" in buttons
    assert buttons["EGASP_OpenQueryPanel"].get("id") == "EGASP_InsertFormula"


def test_build_xlam_embeds_query_panel(tmp_path):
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
        ):
            assert symbol in helpers
        code = workbook.get_module("frmEGASPQuery")
        assert code.startswith('Attribute VB_Name = "frmEGASPQuery"')
        assert "UserForm_Initialize" in code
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
            "LayoutInputRows",
            "UpdatePropertyCards",
            "chkProp0",
            "imgLogo",
            "cboGroup",
            "cboLayout",
            "chkIncludeHeader",
        ):
            assert symbol in code
        assert all(ord(character) < 128 for character in code)

        assert xlam.FORM_WIDTH == 660
        assert xlam.FORM_HEIGHT == 452
        assert (tmp_path / "egasp-logo.bmp").is_file()
        assert (tmp_path / "egasp-logo.bmp").read_bytes()[:2] == b"BM"
        forms = {form.name: form for form in workbook.forms()}
        controls = {control.name for control in forms["frmEGASPQuery"].walk()}
        assert set(xlam.FORM_CONTROL_NAMES) <= controls
        assert {
            "fraBanner",
            "imgLogo",
            "lblLogoFallback",
            "fraGroup",
            "fraInput",
            "fraPreview",
            "fraFooter",
            "cboGroup",
            "cboLayout",
            "chkIncludeHeader",
            "btnSaveGroup",
            "btnDeleteGroup",
            "btnSelectAll",
            "btnReset",
        } <= controls
        assert {f"fraProp{index}" for index in range(9)} <= controls
        assert {f"chkProp{index}" for index in range(9)} <= controls
        assert {f"lblPropName{index}" for index in range(9)} <= controls
        assert {f"lblPropCode{index}" for index in range(9)} <= controls
        assert {"cboOut", "txtFormula", "lblOutInfo"}.isdisjoint(controls)
        assert "MSForms" in {reference.name for reference in workbook.references()}
