"""内嵌系数模型边界回归：标量/批量一致、SR-1 覆盖边界与 dh/ds 参考态。"""

from __future__ import annotations

import numpy as np
import pytest

from egasp.compiled import get_runtime
from egasp.data import _egw_sr1, _egw_tp5

CASES = (
    ("tp5", _egw_tp5, (-35.0, -20.0, 0.0, 25.0, 80.0, 100.0)),
    ("sr1", _egw_sr1, (-35.0, -20.0, 25.0, 80.0, 100.0)),
)
PROPS = ("rho", "mu", "cp", "k", "h", "s")


@pytest.mark.parametrize(("dataset", "module", "temps"), CASES)
def test_scalar_batch_and_adapter_agree_on_grid(dataset: str, module, temps: tuple[float, ...]) -> None:
    runtime = get_runtime(dataset)
    temp_arr = np.asarray(temps, dtype=float)
    for vol in (10.0, 50.0, 90.0):
        w = runtime.mass_fraction(vol)
        for prop in PROPS:
            scalar = np.array([module.evaluate(prop, w, float(t)) for t in temp_arr])
            batch = module.evaluate_many(prop, w, temp_arr)
            adapter_batch = runtime.at_many(vol, temp_arr)[prop]
            np.testing.assert_allclose(batch, scalar, rtol=1e-9, atol=1e-7, equal_nan=True)
            np.testing.assert_allclose(adapter_batch, scalar, rtol=1e-9, atol=1e-7, equal_nan=True)


@pytest.mark.parametrize("vol", [0.0, 5.0, 95.0, 100.0])
def test_sr1_coverage_edge_scalar_and_batch_both_nan(vol: float) -> None:
    runtime = get_runtime("sr1")
    w = runtime.mass_fraction(vol)
    temps = np.array([25.0, 80.0])
    single = runtime.at(vol, 25.0)
    batch = runtime.at_many(vol, temps)
    for prop in PROPS:
        assert np.isnan(single[prop])
        assert not np.isfinite(_egw_sr1.evaluate(prop, w, 25.0))
        assert not np.isfinite(_egw_sr1.evaluate_many(prop, w, temps)).any()
        assert not np.isfinite(batch[prop]).any()


def test_sr1_phase_limits_keep_known_anchor_and_mask_100_percent() -> None:
    runtime = get_runtime("sr1")
    assert runtime.phase_limits(95.0) == pytest.approx((-19.4, 158.3))
    assert all(np.isnan(runtime.phase_limits(100.0)))
    assert runtime.phase(95.0, 25.0) == "single_phase"
    assert runtime.phase(100.0, 25.0) == "phase_invalid"


@pytest.mark.parametrize(("dataset", "module"), [("tp5", _egw_tp5), ("sr1", _egw_sr1)])
def test_sensible_increments_change_sign_around_reference_temperature(dataset: str, module) -> None:
    runtime = get_runtime(dataset)
    w = runtime.mass_fraction(50.0)
    assert module.evaluate("dh", w, 25.0) == pytest.approx(0.0, abs=1e-9)
    assert module.evaluate("ds", w, 25.0) == pytest.approx(0.0, abs=1e-9)
    assert module.evaluate("dh", w, 35.0) > 0.0
    assert module.evaluate("dh", w, 15.0) < 0.0
    assert module.evaluate("ds", w, 35.0) > 0.0
    assert module.evaluate("ds", w, 15.0) < 0.0


def test_sr1_10_and_90_vol_percent_are_finite() -> None:
    runtime = get_runtime("sr1")
    for vol in (10.0, 90.0):
        point = runtime.at(vol, 25.0)
        assert all(np.isfinite(value) for value in point.values())
