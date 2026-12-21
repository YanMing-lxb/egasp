"""EGW 内嵌系数模型热力学导数一致性回归。"""

from __future__ import annotations

import math

import numpy as np
import pytest

from egasp import PROPERTY_NAMES, Mixture
from egasp._datasets import get_dataset

CASES = {
    "tp5": [0.0, 0.3, 0.5, 0.9, 1.0],
    "sr1": [0.1, 0.3, 0.5, 0.7, 0.9],
}


@pytest.mark.parametrize("dataset", ["tp5", "sr1"])
def test_dataset_exposes_validated_model_contract(dataset: str) -> None:
    record = get_dataset(dataset)
    assert record.metadata["dataset"]["id"] == f"egw.{dataset}"
    assert record.model_version == record.metadata["version"]
    assert record.units["rho"] == "kg/m³"
    assert record.reference_pressure_kpa == pytest.approx(101.325, abs=1e-9)
    mix = Mixture(0.5, dataset=dataset)
    assert record.model.valid_range(mix.mass_fraction) == pytest.approx(mix.valid_range, abs=1e-12)


@pytest.mark.parametrize(
    ("dataset", "w"),
    [("tp5", w) for w in CASES["tp5"]] + [("sr1", w) for w in CASES["sr1"]],
)
def test_dh_dt_and_ds_dt_match_cp_definition(dataset: str, w: float) -> None:
    mix = Mixture(w, dataset=dataset)
    lo, hi = mix.valid_range
    temps = np.linspace(lo + 0.05 * (hi - lo), hi - 0.05 * (hi - lo), 12)
    eps = 1e-3
    h_hi = mix.property("h", temps + eps)
    h_lo = mix.property("h", temps - eps)
    s_hi = mix.property("s", temps + eps)
    s_lo = mix.property("s", temps - eps)
    cp = mix.property("cp", temps)
    dh_dt = (h_hi - h_lo) / (2.0 * eps)
    ds_dt = (s_hi - s_lo) / (2.0 * eps)
    assert np.allclose(dh_dt, cp, rtol=3e-4, atol=1e-4)
    assert np.allclose(ds_dt, cp / (temps + 273.15), rtol=3e-4, atol=1e-7)


@pytest.mark.parametrize("dataset", ["tp5", "sr1"])
@pytest.mark.parametrize("coord", ["h", "s"])
def test_scalar_and_array_paths_are_identical(dataset: str, coord: str) -> None:
    mix = Mixture(0.5, dataset=dataset)
    lo, hi = mix.valid_range
    temps = np.linspace(lo + 0.1, hi - 0.1, 9)
    values = mix.property(coord, temps)
    solved = mix.temperature(**{coord: values})
    assert np.max(np.abs(solved - temps)) <= 1e-9
    for index in (0, 4, 8):
        t = float(temps[index])
        state = mix.state(T=t)
        assert getattr(state, coord) == pytest.approx(float(values[index]), rel=1e-12, abs=1e-9)
        solved_scalar = mix.temperature(**{coord: getattr(state, coord)})
        assert solved_scalar == pytest.approx(t, abs=1e-9)


@pytest.mark.parametrize("dataset", ["tp5", "sr1"])
def test_reference_state_temperature_is_finite_and_monotonic(dataset: str) -> None:
    mix = Mixture(0.5, dataset=dataset)
    state = mix.state(T=25.0)
    assert all(math.isfinite(getattr(state, name)) for name in PROPERTY_NAMES)
    assert state.h < mix.state(T=25.1).h
    assert state.s < mix.state(T=25.1).s


def test_temperature_basis_mapping_uses_shared_constants() -> None:
    from egasp._model import _T_LO, _T_SPAN, _cheb_arg, _pow_arg

    assert (_T_LO, _T_SPAN) == (-50.0, 175.0)
    assert _cheb_arg(_T_LO) == -1.0
    assert _cheb_arg(_T_LO + _T_SPAN) == 1.0
    assert _pow_arg(_T_LO) == 0.0
    assert _pow_arg(_T_LO + _T_SPAN) == 1.0


@pytest.mark.parametrize("dataset", ["tp5", "sr1"])
def test_mixed_basis_plan_matches_individual_property_evaluations(dataset: str) -> None:
    mix = Mixture(0.5, dataset=dataset)
    lo, hi = mix.valid_range
    for temp in (lo + 0.5, 10.0, 25.0, hi - 0.5):
        state = mix.state(T=temp)
        for name in PROPERTY_NAMES:
            assert getattr(state, name) == pytest.approx(mix.property(name, temp), rel=1e-13, abs=1e-12)
        array_rows = mix.properties(temp)
        for row, name in enumerate(PROPERTY_NAMES):
            assert float(array_rows[row]) == pytest.approx(mix.property(name, temp), rel=1e-13, abs=1e-12)
