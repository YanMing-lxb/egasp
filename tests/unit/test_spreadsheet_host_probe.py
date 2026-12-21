"""校验 Excel/WPS 宿主探针与桥接构建脚本使用的金值均来自当前桥接契约。"""

from __future__ import annotations

import inspect
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

from egasp import spreadsheet_bridge
from egasp._abi_contract import render_c_header

ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / "tools" / "build" / "spreadsheet_host_probe.py"
C_PROBE = ROOT / "tools" / "build" / "spreadsheet_probe.c"
BRIDGE_BUILD = ROOT / "tools" / "build" / "spreadsheet_bridge.py"

# 公式文本 → (prop, basis, fraction, temperature, unit)
CASES = {
    '=EGASP("CP","v",0.5,25)': (2, 1, 0.5, 25.0, 1),
    '=EGASP("enthalpy",,0.5,25)': (5, 1, 0.5, 25.0, 1),
    '=EGASP("s","vf",0.5,25)': (6, 1, 0.5, 25.0, 1),
    '=EGASP("entropy","vf",0.5,25)': (6, 1, 0.5, 25.0, 1),
    '=EGASP("k","volume",0.5,25)': (3, 1, 0.5, 25.0, 1),
    '=EGASP("mu","vf",0.5,25)': (4, 1, 0.5, 25.0, 1),
    '=EGASP("tf","vf",0.5)': (7, 1, 0.5, 25.0, 1),
    '=EGASP("tb","vf",0.5,,"K")': (8, 1, 0.5, 298.15, 2),
    '=EGASP("mf","vf",0.5)': (10, 1, 0.5, 25.0, 1),
    '=EGASP("phi","MF",0.5272704841435676)': (9, 2, 0.5272704841435676, 25.0, 1),
    '=EGASP("density","vf",0.5,298.15,"K")': (1, 1, 0.5, 298.15, 2),
}


def _load_module(name: str, path: Path):
    spec = spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_probe_golden_values_match_bridge() -> None:
    probe = _load_module("spreadsheet_host_probe", PROBE)
    formulas = dict(probe.FORMULAS)
    for formula, args in CASES.items():
        assert formula in formulas, f"探针缺少公式用例: {formula}"
        status, actual = spreadsheet_bridge.evaluate_property(*args)
        assert status == spreadsheet_bridge.BridgeStatus.SUCCESS, formula
        expected = formulas[formula]
        assert actual == pytest.approx(expected, rel=1e-12, abs=1e-12), formula


def test_probe_enthalpy_uses_zero_celsius_reference() -> None:
    probe = _load_module("spreadsheet_host_probe", PROBE)
    formulas = dict(probe.FORMULAS)
    h_value = formulas['=EGASP("enthalpy",,0.5,25)']
    assert h_value == spreadsheet_bridge.evaluate_property(5, 1, 0.5, 25.0, 1)[1]
    assert h_value != 82891.89194087601


def test_c_probe_uses_generated_contract_header() -> None:
    source = C_PROBE.read_text(encoding="utf-8")
    assert '#include "egasp_abi_contract.h"' in source
    for macro in (
        "EGASP_ABI_VERSION_CODE",
        "EGASP_PROP_RHO",
        "EGASP_PROP_MF",
        "EGASP_PROP_S",
        "EGASP_STATUS_OUT_OF_RANGE",
        "EGASP_STATUS_NOT_AVAILABLE",
        "EGASP_BASIS_VF",
        "EGASP_UNIT_K",
    ):
        assert macro in source
    assert "fabs(value - 1064" not in source
    assert "fabs(value + 289" not in source


def test_c_header_goldens_match_bridge() -> None:
    build = _load_module("spreadsheet_bridge_build", BRIDGE_BUILD)
    header = render_c_header(build.GOLDEN_PROBE_VALUES)
    density = spreadsheet_bridge.evaluate_property(1, 1, 0.5, 298.15, 2)[1]
    mass = spreadsheet_bridge.evaluate_property(10, 1, 0.5, 25.0, 1)[1]
    entropy = spreadsheet_bridge.evaluate_property(6, 1, 0.5, 25.0, 1)[1]
    assert f"#define EGASP_GOLDEN_RHO {density!r}" in header
    assert f"#define EGASP_GOLDEN_MASS_FRACTION {mass!r}" in header
    assert f"#define EGASP_GOLDEN_S {entropy!r}" in header


def test_cli_self_check_golden_values_match_bridge() -> None:
    build = _load_module("spreadsheet_bridge_build", BRIDGE_BUILD)
    source = inspect.getsource(build.build_cli)
    assert "GOLDEN_VALUES" in source
    literals = build.GOLDEN_VALUES
    cases = {
        "rho": (1, 1, 0.5, 25.0, 1),
        "cp": (2, 1, 0.5, 25.0, 1),
        "k": (3, 1, 0.5, 25.0, 1),
        "mu": (4, 1, 0.5, 25.0, 1),
        "h": (5, 1, 0.5, 25.0, 1),
        "s": (6, 1, 0.5, 25.0, 1),
    }
    assert set(literals) == set(cases)
    for name, args in cases.items():
        actual = spreadsheet_bridge.evaluate_property(*args)[1]
        assert literals[name] == pytest.approx(actual, rel=1e-12, abs=1e-12), name
