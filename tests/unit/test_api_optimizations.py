"""API 优化回归：命名结果、单位一致性、别名、标量校验与派生量。"""

from __future__ import annotations

import dataclasses
import math

import numpy as np
import pytest

import egasp
from egasp import (
    EGASP,
    FBPropsResult,
    InvalidInputError,
    PropsResult,
    State,
    compile_tp5_mixture,
)


def test_props_result_is_named_tuple_and_keeps_legacy_order() -> None:
    result = egasp.props(25.0, "volume", 0.5)
    assert isinstance(result, PropsResult)
    assert result._fields == ("mass", "volume", "freezing", "boiling", "rho", "cp", "k", "mu", "h", "s")
    mass, volume, freezing, boiling, rho, cp, k, mu, h, s = result
    assert (result.mass, result.volume, result.rho, result.s) == (mass, volume, rho, s)
    assert result[4] == rho and result[9] == s
    assert all(math.isfinite(value) for value in (rho, cp, k, mu, h, s))
    assert freezing is not None and boiling is not None


def test_state_property_order_is_unified() -> None:
    state = egasp.state(25.0, "volume", 0.5)
    assert isinstance(state, State)
    assert state.property_names == ("rho", "mu", "cp", "k", "h", "s")
    assert state.props == (state.rho, state.mu, state.cp, state.k, state.h, state.s)
    assert tuple(field.name for field in dataclasses.fields(State))[-6:] == state.property_names
    assert state["mu"] == state.mu


def test_fb_props_returns_named_tuple_and_supports_kelvin() -> None:
    celsius = egasp.fb_props(0.5)
    kelvin = egasp.fb_props(0.5, temp_unit="K")
    assert isinstance(celsius, FBPropsResult)
    assert celsius == (celsius.mass, celsius.volume, celsius.freezing, celsius.boiling)
    assert kelvin.freezing == pytest.approx(celsius.freezing + 273.15)
    assert kelvin.boiling == pytest.approx(celsius.boiling + 273.15)
    assert kelvin.mass == celsius.mass and kelvin.volume == celsius.volume
    with pytest.raises(InvalidInputError):
        egasp.fb_props(0.5, temp_unit="F")


def test_compiled_mixture_temp_unit_and_aliases() -> None:
    mixture_c = compile_tp5_mixture(0.5)
    mixture_k = compile_tp5_mixture(0.5, temp_unit="K")
    assert mixture_k.temp_unit == "K"
    assert mixture_k.rho(298.15) == pytest.approx(mixture_c.rho(25.0), abs=1e-12)
    assert mixture_k.prop("density", 298.15) == pytest.approx(mixture_c.prop("rho", 25.0), abs=1e-12)
    assert mixture_c.prop("entropy", 25.0) == pytest.approx(mixture_c.prop("s", 25.0), abs=1e-12)
    assert mixture_k.evaluate(np.array([298.15, 303.15]))[0, 0] == pytest.approx(mixture_c.rho(25.0), abs=1e-12)
    assert mixture_k.to_dict(298.15)["rho"] == pytest.approx(mixture_c.rho(25.0), abs=1e-12)
    with pytest.raises(InvalidInputError):
        compile_tp5_mixture(0.5, temp_unit="F")


def test_prop_accepts_mass_fraction_query_type() -> None:
    eg = EGASP()
    mass_fraction = 0.5272704841435676
    assert eg.prop(25.0, mass_fraction, "rho", query_type="mass") == pytest.approx(eg.prop(25.0, 0.5, "rho"), abs=1e-12)
    assert egasp.prop(25.0, mass_fraction, "rho", query_type="m") == pytest.approx(eg.prop(25.0, 0.5, "rho"), abs=1e-12)
    with pytest.raises(InvalidInputError):
        eg.prop(25.0, 0.5, "rho", query_type="concentration")


@pytest.mark.parametrize("bad", [np.array([25.0, 30.0]), "25", True, None])
@pytest.mark.parametrize(
    "call",
    [
        lambda bad: egasp.props(bad, "volume", 0.5),
        lambda bad: egasp.state(bad, "volume", 0.5),
        lambda bad: egasp.phase(bad, "volume", 0.5),
        lambda bad: egasp.derived(bad, "volume", 0.5),
    ],
)
def test_scalar_entrypoints_reject_non_scalar_with_clear_error(call, bad) -> None:
    with pytest.raises(InvalidInputError):
        call(bad)


def test_fb_props_rejects_array_concentration() -> None:
    with pytest.raises(InvalidInputError):
        egasp.fb_props(np.array([0.5]))


def test_state_derived_matches_derived_and_preserves_nan_semantics() -> None:
    state = egasp.state(25.0, "volume", 0.5)
    derived = egasp.derived(25.0, "volume", 0.5)
    assert state.derived() == derived
    assert derived["pr"] == pytest.approx(derived["nu"] / derived["alpha"])
    invalid = egasp.state(101.0, "volume", 0.0)
    assert invalid.phase == "phase_invalid"
    assert all(math.isnan(value) for value in invalid.derived().values())
