"""校验 Excel/WPS 宿主探针中的数值金值仍与当前桥接实现一致。"""

from __future__ import annotations

import inspect
import re
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

from egasp import spreadsheet_bridge

ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / "tools" / "build" / "spreadsheet_host_probe.py"
C_PROBE = ROOT / "tools" / "build" / "spreadsheet_probe.c"
BRIDGE_BUILD = ROOT / "tools" / "build" / "spreadsheet_bridge.py"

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


def test_c_probe_golden_values_match_bridge() -> None:
    source = C_PROBE.read_text(encoding="utf-8")

    density = spreadsheet_bridge.evaluate_property(1, 1, 0.5, 298.15, 2)[1]
    density_literals = re.findall(r"fabs\(value - ([\d.]+)\) > 1e-10", source)
    assert len(density_literals) == 2
    for literal in density_literals:
        assert float(literal) == pytest.approx(density, rel=1e-12, abs=1e-12)

    mass = spreadsheet_bridge.evaluate_property(8, 1, 0.5, 25.0, 1)[1]
    mass_match = re.search(r"fabs\(value - ([\d.]+)\) > 1e-12", source)
    assert mass_match
    assert float(mass_match.group(1)) == pytest.approx(mass, rel=1e-12, abs=1e-12)

    entropy = spreadsheet_bridge.evaluate_property(10, 1, 0.5, 25.0, 1)[1]
    entropy_match = re.search(r"fabs\(value \+ ([\d.]+)\) > 1e-9", source)
    assert entropy_match
    assert -float(entropy_match.group(1)) == pytest.approx(entropy, rel=1e-12, abs=1e-12)


def test_cli_self_check_golden_values_match_bridge() -> None:
    spec = spec_from_file_location("spreadsheet_bridge_build", BRIDGE_BUILD)
    assert spec is not None and spec.loader is not None
    build = module_from_spec(spec)
    spec.loader.exec_module(build)
    source = inspect.getsource(build.build_cli)
    block = re.search(r"expected_values = \{(.*?)\}", source, re.S)
    assert block
    literals = {name: float(value) for name, value in re.findall(r'"(\w+)":\s*([-\d.]+)', block.group(1))}
    cases = {
        "rho": (1, 1, 0.5, 25.0, 1),
        "cp": (2, 1, 0.5, 25.0, 1),
        "k": (4, 1, 0.5, 25.0, 1),
        "mu": (5, 1, 0.5, 25.0, 1),
        "h": (3, 1, 0.5, 25.0, 1),
        "s": (10, 1, 0.5, 25.0, 1),
    }
    assert set(literals) == set(cases)
    for name, args in cases.items():
        actual = spreadsheet_bridge.evaluate_property(*args)[1]
        # egasp.exe JSON 输出保留 12 位小数。
        assert literals[name] == pytest.approx(actual, rel=1e-11, abs=1e-11), name
