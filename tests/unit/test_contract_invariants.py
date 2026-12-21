"""单一来源注册表的一致性校验与跨产物变异测试。"""

from __future__ import annotations

import importlib.util
import sys
import types
from dataclasses import replace
from pathlib import Path

import pytest

from egasp import __main__ as cli
from egasp import spreadsheet_bridge as runtime_bridge
from egasp._abi_contract import preview_contract, render_c_header, render_vba_module
from egasp._golden import GOLDEN_VALUES
from egasp._properties import PROPERTY_NAMES
from egasp._registry import REGISTRY, ContractRegistry, PropertyKind, validate_registry
from egasp._state import State

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "src", ROOT / "tools", ROOT / "tools" / "build"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))


def _load_tool(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    had_cffi = "cffi" in sys.modules
    if not had_cffi:
        sys.modules["cffi"] = types.SimpleNamespace(FFI=object)
    try:
        spec.loader.exec_module(module)
    finally:
        if not had_cffi:
            sys.modules.pop("cffi", None)
    return module


preview = _load_tool("preview_mutation_tools", "tools/build/preview_query_panel.py")
xlam = _load_tool("xlam_mutation_tools", "tools/build/spreadsheet_xlam.py")
host_probe = _load_tool("probe_mutation_tools", "tools/build/spreadsheet_host_probe.py")
candidate = _load_tool("candidate_mutation_tools", "tools/build/spreadsheet_candidate.py")
bridge_build = _load_tool("bridge_mutation_tools", "tools/build/spreadsheet_bridge.py")


def _with_props(registry: ContractRegistry = REGISTRY, **changes: dict[str, object]) -> ContractRegistry:
    properties = tuple(
        replace(spec, **changes[spec.code]) if spec.code in changes else spec for spec in registry.properties
    )
    return replace(registry, properties=properties)


def _with_panel(registry: ContractRegistry, key: str, value: str) -> ContractRegistry:
    panel_text = tuple((k, (value, value)) if k == key else (k, pair) for k, pair in registry.panel_text)
    return replace(registry, panel_text=panel_text)


def _state_property_fields() -> tuple[str, ...]:
    fields = tuple(State.__dataclass_fields__)
    return tuple(name for name in fields if name in PROPERTY_NAMES)


def _assert_state_contract(registry: ContractRegistry) -> None:
    registered = tuple(spec.code for spec in registry.properties if spec.kind is PropertyKind.THERMAL)
    if registered != _state_property_fields():
        raise ValueError(f"State 字段顺序与注册表热物性顺序不一致：{_state_property_fields()} != {registered}")


def test_registry_default_is_valid_and_state_fields_align():
    validate_registry()
    _assert_state_contract(REGISTRY)
    assert _state_property_fields() == ("rho", "cp", "k", "mu", "h", "s")


def test_mutation_property_zh_updates_cli_and_vba():
    mutated = _with_props(rho={"zh": "RhoX"})
    display, _formats, _cols, _rows = cli.build_display_tables(mutated)
    assert display["rho"][0] == "RhoX"
    assert 'Case "rho": EGASP_PropertyNameZh = "RhoX"' in render_vba_module(mutated)
    assert 'Case "rho": EGASP_PropertyNameZh = "RhoX"' not in render_vba_module()


def test_mutation_property_unit_updates_cli_vba_and_preview():
    mutated = _with_props(rho={"si_unit": "kg/m^3"})
    display, _formats, _cols, _rows = cli.build_display_tables(mutated)
    assert display["rho"][1] == "kg/m^3"
    assert 'Case "rho": EGASP_PropertySiUnit = "kg/m^3"' in render_vba_module(mutated)
    assert preview_contract(mutated)["properties"]["rho"]["siUnit"] == "kg/m^3"


def test_mutation_cli_format_updates_single_and_multi_tables():
    mutated = _with_props(rho={"cli_format": ".5f"})
    _display, formats, cols, _rows = cli.build_display_tables(mutated)
    assert formats["rho"] == ".5f"
    assert ("rho", ".5f") in cols


def test_mutation_alias_updates_vba_and_preview_contract():
    aliases = (*REGISTRY.property_by_code["rho"].aliases, "densx")
    mutated = _with_props(rho={"aliases": aliases})
    validate_registry(mutated)
    assert preview_contract(mutated)["propertyAliases"]["densx"] == "rho"
    assert 'Case "densx": EGASP_CanonicalProperty = "rho"' in render_vba_module(mutated)


def test_mutation_property_id_updates_c_header_and_fails_validation():
    mutated = _with_props(rho={"prop_id": 99})
    assert "#define EGASP_PROP_RHO 99" in render_c_header(registry=mutated)
    with pytest.raises(ValueError, match="物性编号"):
        validate_registry(mutated)


def test_mutation_conversion_updates_vba_wrapper_and_preview():
    conversion = REGISTRY.property_by_code["rho"].conversion("IP")
    mutated = _with_props(rho={"conversions": (("IP", replace(conversion, mul=0.06)),)})
    assert "*0.06" in render_vba_module(mutated)
    assert preview_contract(mutated)["properties"]["rho"]["convert"]["IP"]["mul"] == 0.06


def test_mutation_status_updates_c_header_and_vba():
    statuses = tuple((name, 9 if name == "SUCCESS" else value) for name, value in REGISTRY.statuses)
    mutated = replace(REGISTRY, statuses=statuses)
    assert "#define EGASP_STATUS_SUCCESS 9" in render_c_header(registry=mutated)
    assert "Public Const EGASP_STATUS_SUCCESS As Long = 9" in render_vba_module(mutated)


def test_mutation_abi_version_updates_all_generated_contracts():
    mutated = replace(REGISTRY, abi_version="1.2")
    assert "#define EGASP_ABI_VERSION_CODE 102" in render_c_header(registry=mutated)
    assert "Public Const EGASP_ABI_VERSION_CODE As Long = 102" in render_vba_module(mutated)
    assert preview_contract(mutated)["abiVersion"] == "1.2"
    assert preview_contract(mutated)["abiVersionCode"] == 102


def test_mutation_code_symbol_updates_c_and_vba_without_changing_code_value():
    bases = (replace(REGISTRY.bases[0], symbol="VX"), *REGISTRY.bases[1:])
    units = (replace(REGISTRY.temperature_units[0], symbol="CX"), *REGISTRY.temperature_units[1:])
    mutated = replace(REGISTRY, bases=bases, temperature_units=units)
    validate_registry(mutated)
    header = render_c_header(registry=mutated)
    vba = render_vba_module(mutated)
    assert "#define EGASP_BASIS_VX 1" in header and "#define EGASP_BASIS_MF 2" in header
    assert "#define EGASP_UNIT_CX 1" in header and "#define EGASP_UNIT_K 2" in header
    assert "Public Const EGASP_BASIS_VX As Long = 1" in vba
    assert "Public Const EGASP_UNIT_CX As Long = 1" in vba


def test_mutation_unit_system_updates_vba_and_preview():
    first = REGISTRY.unit_systems[0]
    mutated = replace(
        REGISTRY,
        unit_systems=(replace(first, en="SI-X"), *REGISTRY.unit_systems[1:]),
    )
    assert 'Case "SI": EGASP_UnitSystemNameEn = "SI-X"' in render_vba_module(mutated)
    assert preview_contract(mutated)["unitSystems"][0]["en"] == "SI-X"


def test_mutation_property_kind_updates_groups_in_vba_and_preview():
    mutated = _with_props(tf={"kind": PropertyKind.THERMAL, "source": "property"})
    validate_registry(mutated)
    assert preview_contract(mutated)["groups"]["thermal"].endswith(",tf")
    assert 'EGASP_GroupCodes = "rho,cp,k,mu,h,s,tf"' in render_vba_module(mutated)


def test_mutation_panel_text_updates_vba_text_and_preview_html():
    mutated = _with_panel(REGISTRY, "title", "EGASP X")
    vba = preview._panel_text_from_registry(mutated)
    assert vba["zh"]["title"] == "EGASP X"
    from egasp._abi_contract import render_vba_text_module

    assert 'Case "title": EGASP_TextZh = "EGASP X"' in render_vba_text_module(mutated)
    html = preview.render_html({"version": "test"}, registry=mutated)
    assert '"title":"EGASP X"' in html


def test_mutation_layout_updates_vba_xlam_and_preview_html():
    grid = replace(REGISTRY.card_grid, columns=3)
    mutated = replace(REGISTRY, card_grid=grid)
    validate_registry(mutated)
    assert "Public Const EGASP_CARD_COLUMNS As Long = 3" in render_vba_module(mutated)
    controls = xlam._property_card_controls(grid, tuple(spec.code for spec in mutated.properties))
    assert controls[0][3:7] == (4, 54, 79, 32)
    contract = preview_contract(mutated)
    assert contract["layout"]["columns"] == 3 and contract["layout"]["rows"] == 4
    html = preview.render_html({"version": "test"}, registry=mutated)
    assert '"columns":3,"rows":4' in html


def test_mutation_golden_density_propagates_to_header_probe_installer_and_bridge():
    mutated = {**GOLDEN_VALUES, "rho": 1234.5}
    assert "#define EGASP_GOLDEN_RHO 1234.5" in render_c_header(mutated)
    formulas = dict(host_probe.build_formulas(mutated))
    assert formulas['=EGASP("rho","vf",0.5)'] == 1234.5
    assert candidate.golden_rho_define(mutated) == "-dGoldenRhoText=1234.50"
    assert bridge_build.golden_rho_text(mutated) == "1234.50"


def test_mutation_source_rejects_unknown_and_static_bridge_map_stays_complete():
    assert {spec.source for spec in REGISTRY.properties if spec.kind is not PropertyKind.THERMAL} == set(
        runtime_bridge._SOURCE_GETTERS
    )
    mutated = _with_props(tf={"source": "unknown_source"})
    assert preview_contract(mutated)["properties"]["tf"]["source"] == "unknown_source"
    with pytest.raises(ValueError, match="非法 source"):
        validate_registry(mutated)


def test_mutation_property_order_updates_contracts_and_breaks_state_alignment():
    properties = list(REGISTRY.properties)
    rho, cp = properties[0], properties[1]
    properties[0] = replace(cp, prop_id=1)
    properties[1] = replace(rho, prop_id=2)
    mutated = replace(REGISTRY, properties=tuple(properties))
    validate_registry(mutated)
    assert preview_contract(mutated)["codes"][:2] == ["cp", "rho"]
    _display, _formats, cols, _rows = cli.build_display_tables(mutated)
    assert [code for code, _fmt in cols[:2]] == ["cp", "rho"]
    header = render_c_header(registry=mutated)
    assert "#define EGASP_PROP_CP 1" in header and "#define EGASP_PROP_RHO 2" in header
    with pytest.raises(ValueError, match="State 字段顺序"):
        _assert_state_contract(mutated)
