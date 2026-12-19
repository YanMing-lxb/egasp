"""命名结果对象 State、相态与派生量接口。"""

from __future__ import annotations

import math

import pytest

import egasp
from egasp import EGASP, State


def test_state_matches_props_and_named_access() -> None:
    eg = EGASP()
    mass, volume, freezing, boiling, rho, cp, k, mu, h, s = eg.props(25.0, "volume", 0.5)
    state = eg.state(25.0, "volume", 0.5)
    assert isinstance(state, State)
    assert state.dataset == "tp5"
    assert state.temperature_c == 25.0
    assert state.mass_fraction == mass
    assert state.volume_fraction == volume
    assert state.freezing_c == freezing
    assert state.boiling_c == boiling
    assert state.phase == "single_phase"
    assert state.props == (rho, mu, cp, k, h, s)
    assert state["rho"] == rho
    assert state.as_dict()["k"] == k
    with pytest.raises(KeyError):
        _ = state["unknown"]


def test_state_kelvin_input_reports_celsius_fields() -> None:
    eg = EGASP()
    c = eg.state(25.0, "volume", 0.5)
    k = eg.state(298.15, "volume", 0.5, temp_unit="K")
    assert k.temperature_c == pytest.approx(25.0, abs=1e-9)
    assert k.rho == pytest.approx(c.rho, rel=1e-12)
    assert k.freezing_c == c.freezing_c


def test_phase_and_derived_consistent_with_state() -> None:
    eg = EGASP()
    assert eg.phase(25.0, "volume", 0.5) == "single_phase"
    assert eg.phase(101.0, "volume", 0.0) == "phase_invalid"
    derived = eg.derived(25.0, "volume", 0.5)
    state = eg.state(25.0, "volume", 0.5)
    assert derived["nu"] == pytest.approx(state.mu / state.rho, rel=1e-12)
    assert derived["alpha"] == pytest.approx(state.k / (state.rho * state.cp), rel=1e-12)
    assert derived["pr"] == pytest.approx(state.cp * state.mu / state.k, rel=1e-12)
    invalid = eg.derived(101.0, "volume", 0.0)
    assert all(math.isnan(value) for value in invalid.values())


def test_module_level_state_matches_engine() -> None:
    state = egasp.state(25.0, "volume", 0.5)
    assert state.rho == EGASP().state(25.0, "volume", 0.5).rho
    assert state.volume_fraction == 0.5
    assert egasp.phase(25.0, "volume", 0.5) == "single_phase"
    assert egasp.phase(101.0, "volume", 0.0) == "phase_invalid"
    derived = egasp.derived(25.0, "volume", 0.5)
    assert derived["pr"] == pytest.approx(state.cp * state.mu / state.k, rel=1e-12)
