"""表格 ABI 单一事实来源：编号、版本与生成物必须一致。"""

from __future__ import annotations

import re
from pathlib import Path

from egasp import _abi_contract as contract
from egasp import spreadsheet_bridge

ROOT = Path(__file__).resolve().parents[2]


def test_property_ids_are_continuous_and_follow_core_order() -> None:
    mapping = [(spec.prop_id, spec.code) for spec in contract.PROPERTY_SPECS]
    assert mapping == [
        (1, "rho"),
        (2, "cp"),
        (3, "k"),
        (4, "mu"),
        (5, "h"),
        (6, "s"),
        (7, "tf"),
        (8, "tb"),
        (9, "vf"),
        (10, "mf"),
    ]
    thermal = [spec.code for spec in contract.PROPERTY_SPECS if spec.kind is contract.PropertyKind.THERMAL]
    assert tuple(thermal) == contract.PROPERTY_NAMES


def test_unit_contract_is_single_source() -> None:
    from egasp import PROPERTY_UNITS

    thermal = [spec for spec in contract.PROPERTY_SPECS if spec.kind is contract.PropertyKind.THERMAL]
    assert {spec.code: spec.si_unit for spec in thermal} == dict(PROPERTY_UNITS)
    assert all("*" not in unit and "m3" not in unit for unit in PROPERTY_UNITS.values())


def test_abi_version_is_1_1_with_integer_wire_code() -> None:
    assert contract.ABI_VERSION == "1.1"
    assert contract.ABI_VERSION_CODE == 101
    assert spreadsheet_bridge.ABI_VERSION == "1.1"
    assert spreadsheet_bridge.ABI_VERSION_CODE == 101


def test_basis_aliases_are_derived_from_fraction_specs() -> None:
    assert contract.BASIS_ALIASES == {
        "vf": "vf",
        "v": "vf",
        "vol": "vf",
        "phi": "vf",
        "volume": "vf",
        "volume_fraction": "vf",
        "volume_concentration": "vf",
        "mf": "mf",
        "m": "mf",
        "wm": "mf",
        "mass": "mf",
        "mass_fraction": "mf",
        "mass_concentration": "mf",
    }


def test_status_codes_only_come_from_bridge_status() -> None:
    assert not hasattr(contract, "SUCCESS")
    assert not hasattr(spreadsheet_bridge, "SUCCESS")
    assert spreadsheet_bridge.BridgeStatus is contract.BridgeStatus


def test_generated_vba_is_ascii_and_carries_contract() -> None:
    vba = contract.render_vba_module()
    assert vba.isascii()
    assert all(len(line) < 1024 for line in vba.splitlines())
    assert "Public Const EGASP_ABI_VERSION_CODE As Long = 101" in vba
    assert "Public Const EGASP_PROPERTY_COUNT As Long = 10" in vba
    assert "Public Const EGASP_BASIS_VF As Long = 1" in vba
    assert "Public Const EGASP_BASIS_MF As Long = 2" in vba
    assert "Public Const EGASP_UNIT_C As Long = 1" in vba
    assert "Public Const EGASP_UNIT_K As Long = 2" in vba
    assert 'Case 0: EGASP_PropertyCode = "rho"' in vba
    assert 'Case 9: EGASP_PropertyCode = "mf"' in vba
    assert 'Case "density": EGASP_CanonicalProperty = "rho"' in vba
    assert 'Case "phi": EGASP_CanonicalBasis = "vf"' in vba
    assert "Public Const EGASP_UNIT_SYSTEM_COUNT As Long = 5" in vba
    assert 'Case 4: EGASP_UnitSystemCodeByIndex = "IP"' in vba
    assert 'Case "SI_K", "STARCCM", "IP": EGASP_UnitSystemTempFixed = True' in vba
    for macro in ("EGASP_PROPERTY_COUNT", "EGASP_DisplayUnit", "EGASP_FormulaWrapper"):
        assert macro in vba
    assert [spec.source for spec in contract.PROPERTY_SPECS if spec.kind is not contract.PropertyKind.THERMAL] == [
        "freezing_point",
        "boiling_point",
        "volume_fraction",
        "mass_fraction",
    ]


def test_generated_vba_symbols_cover_every_addin_reference() -> None:
    bas_sources = [path.read_text(encoding="ascii") for path in (ROOT / "addin").glob("*.bas")]
    generated = contract.render_vba_module() + "\n" + contract.render_vba_text_module()
    definition = re.compile(r"^(?:Public\s+|Private\s+)?(?:Function|Sub|Const)\s+(EGASP_[A-Za-z0-9_]+)", re.MULTILINE)
    defined = set(definition.findall(generated + "\n" + "\n".join(bas_sources)))
    referenced: set[str] = set()
    for source in bas_sources:
        for line in source.splitlines():
            code = line.split("'", 1)[0]
            referenced.update(re.findall(r"\bEGASP_[A-Za-z0-9_]+\b", code))
    missing = sorted(referenced - defined)
    assert not missing, f"VBA 引用了未定义的符号：{missing}"


def test_generated_vba_keeps_array_literal_on_one_line() -> None:
    vba = contract.render_vba_module()
    # VBA 没有隐式续行：Array(...) 换行会触发“编译错误: 语法错误”。
    wrapper_lines = [line for line in vba.splitlines() if "EGASP_WrapperTokens = Array(" in line]
    assert len(wrapper_lines) == 1
    assert wrapper_lines[0].rstrip().endswith('"/2326")')
    assert not any(line.rstrip().endswith(("(", ",")) for line in vba.splitlines())


def test_generated_c_header_carries_contract_and_goldens() -> None:
    header = contract.render_c_header({"rho": 1064.7333959645473, "mass_fraction": 0.5272704841435676})
    assert "#define EGASP_ABI_VERSION_CODE 101" in header
    assert "#define EGASP_BASIS_VF 1" in header
    assert "#define EGASP_BASIS_MF 2" in header
    assert "#define EGASP_UNIT_C 1" in header
    assert "#define EGASP_UNIT_K 2" in header
    assert "#define EGASP_PROP_RHO 1" in header
    assert "#define EGASP_PROP_S 6" in header
    assert "#define EGASP_PROP_MF 10" in header
    assert "#define EGASP_STATUS_NOT_AVAILABLE 4" in header
    assert "#define EGASP_GOLDEN_RHO 1064.7333959645473" in header


def test_consumers_no_longer_hand_write_abi_numbers() -> None:
    native = (ROOT / "addin" / "EGASP_Native.bas").read_text(encoding="ascii")
    helpers = (ROOT / "addin" / "EGASP_QueryHelpers.bas").read_text(encoding="ascii")
    probe = (ROOT / "tools" / "build" / "spreadsheet_probe.c").read_text(encoding="utf-8")

    assert "BRIDGE_ABI" not in native
    assert "EGASP_ABI_VERSION_CODE" in native
    assert "EGASP_PropertyId(EGASP_CanonicalProperty(hOut))" in native
    assert "Case 1:" not in native
    assert "Public Function EGASP_CanonicalProperty" not in helpers
    assert "Public Function EGASP_CanonicalBasis" not in helpers
    assert '#include "egasp_abi_contract.h"' in probe
    assert "EGASP_ABI_VERSION_CODE" in probe
    assert re.search(r"version\(\)\s*!=\s*\d+", probe) is None
    for old_id_call in ("query(1,", "query(8,", "query(10,"):
        assert old_id_call not in probe
    form = (ROOT / "addin" / "frmEGASPQuery.bas").read_text(encoding="ascii")
    assert 'Case "sys_si"' not in form
    assert "EGASP_UnitSystemCodeByIndex" in form
    assert "EGASP_UnitSystemNameZh" in form
    assert "EGASP_UnitSystemTempFixed" in form
    assert "Case 1: UnitSystemFromIndex" not in form
    assert "Case 1: UnitSystemLabel" not in form
    assert 'Case "SI_K", "STARCCM": UnitSystemTempUnit' not in form
    preview = (ROOT / "tools" / "build" / "preview_query_panel.py").read_text(encoding="utf-8")
    assert '["SI_K", "STARCCM", "IP"]' not in preview
    assert "systemInfo.fixed" in preview
    assert 'canonicalProperty(code) === "tf"' not in preview


def _decode_vba_string(expr: str) -> str:
    parts: list[str] = []
    for match in re.finditer(r'"((?:[^"]|"")*)"|W\(&H([0-9A-Fa-f]+)\)', expr):
        if match.group(1) is not None:
            parts.append(match.group(1).replace('""', '"'))
        else:
            parts.append(chr(int(match.group(2), 16)))
    return "".join(parts)


def test_generated_vba_text_matches_panel_text_source() -> None:
    from egasp._panel_text import PANEL_TEXT, panel_text_by_language

    vba = contract.render_vba_text_module()
    assert vba.isascii()
    assert all(len(line) < 1024 for line in vba.splitlines())
    assert "Option Private Module" in vba
    expected = panel_text_by_language()
    assert list(expected["zh"]) == list(PANEL_TEXT) == list(expected["en"])
    for suffix, language in (("Zh", "zh"), ("En", "en")):
        function = f"EGASP_Text{suffix}"
        parsed = {
            match.group(1): _decode_vba_string(match.group(2))
            for match in re.finditer(rf'^\s*Case "([^"]+)": {function} = (.+)$', vba, re.M)
        }
        assert parsed == expected[language]
        assert f"Case Else: {function} = key" in vba
    # 关键中文文案仍以 ChrW$ 编码，源码保持纯 ASCII。
    assert 'Case "title": EGASP_TextZh = "EGASP " & EGASP_W(&H7269)' in vba
    assert 'Case "title": EGASP_TextEn = "EGASP Property Query"' in vba


def test_panel_text_has_single_source() -> None:
    form = (ROOT / "addin" / "frmEGASPQuery.bas").read_text(encoding="ascii")
    helpers = (ROOT / "addin" / "EGASP_QueryHelpers.bas").read_text(encoding="ascii")
    preview = (ROOT / "tools" / "build" / "preview_query_panel.py").read_text(encoding="utf-8")
    assert "Private Function Zh(" not in form
    assert "Private Function En(" not in form
    assert "EGASP_TextZh(key)" in form and "EGASP_TextEn(key)" in form
    assert not re.search(r"(?<!EGASP_Text)(?<![A-Za-z0-9_])Zh\(", form)
    assert not re.search(r"(?<!EGASP_Text)(?<![A-Za-z0-9_])En\(", form)
    assert 'EGASP_TextZh("group_all")' in form and 'EGASP_TextEn("group_all")' in form
    assert "PanelText = EGASP_TextZh(key)" in helpers
    assert "ChrW$" not in helpers
    assert "const L = __TEXT__;" in preview
    assert 'title: "EGASP 物性查询"' not in preview
    assert "registry.panel_text" in preview
    assert "panel_text_by_language" not in preview


def test_preview_contract_exposes_single_registry() -> None:
    payload = contract.preview_contract()
    assert payload["abiVersion"] == "1.1"
    assert payload["abiVersionCode"] == 101
    assert payload["codes"] == ["rho", "cp", "k", "mu", "h", "s", "tf", "tb", "vf", "mf"]
    assert payload["propertyAliases"]["density"] == "rho"
    assert payload["basisAliases"]["volume_concentration"] == "vf"
    assert payload["groups"]["thermal"] == "rho,cp,k,mu,h,s"
    assert payload["groups"]["phase"] == "tf,tb,vf,mf"
    assert [unit["code"] for unit in payload["unitSystems"]] == ["SI", "SI_K", "STARCCM", "ENG", "IP"]
    assert [unit["fixed"] for unit in payload["unitSystems"]] == [False, True, True, False, True]
