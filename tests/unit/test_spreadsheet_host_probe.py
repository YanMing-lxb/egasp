"""校验 Excel/WPS 宿主探针中的数值金值仍与当前桥接实现一致。"""

from __future__ import annotations

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

from egasp import spreadsheet_bridge

ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / "tools" / "build" / "spreadsheet_host_probe.py"

# 公式文本 → (prop, basis, fraction, temperature, unit)
CASES = {
    '=EGASP("CP","v",0.5,25)': (2, 1, 0.5, 25.0, 1),
    '=EGASP("enthalpy",,0.5,25)': (3, 1, 0.5, 25.0, 1),
    '=EGASP("s","vf",0.5,25)': (10, 1, 0.5, 25.0, 1),
    '=EGASP("entropy","vf",0.5,25)': (10, 1, 0.5, 25.0, 1),
    '=EGASP("k","volume",0.5,25)': (4, 1, 0.5, 25.0, 1),
    '=EGASP("mu","vf",0.5,25)': (5, 1, 0.5, 25.0, 1),
    '=EGASP("tf","vf",0.5)': (6, 1, 0.5, 25.0, 1),
    '=EGASP("tb","vf",0.5,,"K")': (7, 1, 0.5, 298.15, 2),
    '=EGASP("mf","vf",0.5)': (8, 1, 0.5, 25.0, 1),
    '=EGASP("phi","MF",0.5272704841435676)': (9, 2, 0.5272704841435676, 25.0, 1),
    '=EGASP("density","vf",0.5,298.15,"K")': (1, 1, 0.5, 298.15, 2),
}


def _load_probe():
    spec = spec_from_file_location("spreadsheet_host_probe", PROBE)
    module = module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_probe_golden_values_match_bridge() -> None:
    probe = _load_probe()
    formulas = dict(probe.FORMULAS)
    for formula, args in CASES.items():
        assert formula in formulas, f"探针缺少公式用例: {formula}"
        status, actual = spreadsheet_bridge.evaluate_property(*args)
        assert status == spreadsheet_bridge.SUCCESS, formula
        expected = formulas[formula]
        assert actual == pytest.approx(expected, rel=1e-12, abs=1e-12), formula


def test_probe_enthalpy_uses_zero_celsius_reference() -> None:
    probe = _load_probe()
    formulas = dict(probe.FORMULAS)
    h_value = formulas['=EGASP("enthalpy",,0.5,25)']
    assert h_value == spreadsheet_bridge.evaluate_property(3, 1, 0.5, 25.0, 1)[1]
    assert h_value != 82891.89194087601
