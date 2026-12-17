"""TP5 编译表与 EGASP 公共入口的回归测试。"""

from __future__ import annotations

import numpy as np
import pytest

from egasp import EGASP
from egasp.compiled import (
    CompiledMixture,
    clear_runtime_cache,
    compile_tp5_mixture,
    get_runtime,
)
from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError


@pytest.fixture(scope="module")
def eg() -> EGASP:
    return EGASP()


@pytest.fixture(scope="module")
def cm50() -> CompiledMixture:
    return compile_tp5_mixture(50.0)


def test_names_shape_and_readonly(cm50: CompiledMixture) -> None:
    assert cm50.property_names == ("rho", "mu", "cp", "k", "h", "s")
    assert cm50.table.shape == (6, 176)
    assert not cm50.table.flags.writeable
    assert cm50.quality.shape == (6, 176)
    assert not cm50.quality.flags.writeable
    assert cm50.valid.shape == (6, 176)


def test_lru_cache_identity() -> None:
    assert compile_tp5_mixture(50.0) is compile_tp5_mixture(50.0)
    assert compile_tp5_mixture(33.0) is not compile_tp5_mixture(50.0)


def test_clear_runtime_cache_rebuilds() -> None:
    first = get_runtime("tp5")
    clear_runtime_cache()
    second = get_runtime("tp5")
    assert second is not first
    assert second.metadata["version"] == "0.1.15"


def test_evaluate_shapes(cm50: CompiledMixture) -> None:
    assert cm50.evaluate(25.0).shape == (6,)
    assert cm50.evaluate(np.array([0.0, 25.0, 50.0])).shape == (6, 3)
    assert cm50.evaluate(np.array([[0.0, 25.0], [50.0, 80.0]])).shape == (6, 2, 2)
    values = dict(zip(cm50.property_names, cm50.evaluate(25.0), strict=False))
    assert values["rho"] == pytest.approx(1064.7333959645464)
    assert values["mu"] == pytest.approx(0.0034544592237238047)
    assert values["cp"] > 3000
    # 总表 h 为 T0=25 °C 离线绝对基准 h0（非 0 °C 显热增量）。
    assert np.isfinite(values["h"])
    assert values["h"] == pytest.approx(-187512.959)
    assert values["s"] == pytest.approx(-289.31883)


@pytest.mark.parametrize("prop", ["rho", "mu", "cp", "k", "h", "s"])
def test_single_property_methods(cm50: CompiledMixture, prop: str) -> None:
    scalar = getattr(cm50, prop)(25.0)
    array = getattr(cm50, prop)(np.array([10.0, 25.0, 50.0]))
    assert isinstance(scalar, float)
    assert array.shape == (3,)
    assert np.isfinite(array).all()


def test_arbitrary_volume_interpolates_between_nodes() -> None:
    cm = compile_tp5_mixture(33.0)
    table = dict(zip(cm.property_names, cm.evaluate(25.0), strict=False))
    lo = dict(zip(compile_tp5_mixture(30.0).property_names, compile_tp5_mixture(30.0).evaluate(25.0), strict=False))
    hi = dict(zip(compile_tp5_mixture(35.0).property_names, compile_tp5_mixture(35.0).evaluate(25.0), strict=False))
    assert table["rho"] == pytest.approx((1.0 - 0.6) * lo["rho"] + 0.6 * hi["rho"])


def test_volume_range_rejected() -> None:
    with pytest.raises(PropertyOutOfRangeError):
        compile_tp5_mixture(-1.0)
    with pytest.raises(PropertyOutOfRangeError):
        compile_tp5_mixture(101.0)
    with pytest.raises(InvalidInputError):
        compile_tp5_mixture(float("nan"))


def test_evaluate_out_of_range_and_nonfinite_rejected(cm50: CompiledMixture) -> None:
    with pytest.raises(PropertyOutOfRangeError):
        cm50.evaluate(200.0)
    with pytest.raises(InvalidInputError):
        cm50.evaluate(float("nan"))


def test_pure_water_window() -> None:
    water = compile_tp5_mixture(0.0)
    values = dict(zip(water.property_names, water.evaluate(1.0), strict=False))
    assert values["rho"] == pytest.approx(999.3518, abs=0.01)
    assert water.phase[np.argmin(np.abs(water.T_C - 1.0))] == 0
    assert water.phase[np.argmin(np.abs(water.T_C - 101.0))] == 1


def test_egasp_prop_array_and_kelvin(eg: EGASP) -> None:
    temps = np.array([0.0, 25.0, 50.0, 80.0])
    actual = eg.prop(temps, 0.5, "rho")
    expected = dict(
        zip(compile_tp5_mixture(50.0).property_names, compile_tp5_mixture(50.0).evaluate(temps), strict=False)
    )["rho"]
    np.testing.assert_allclose(actual, expected, rtol=1e-12)
    assert eg.prop(np.array([[0.0, 25.0], [50.0, 80.0]]), 0.5, "rho").shape == (2, 2)
    assert eg.prop(298.15, 0.5, "rho", temp_unit="K") == pytest.approx(1064.7333959645464)
    assert expected[0] > expected[-1]


def test_egasp_props_tuple(eg: EGASP) -> None:
    mass, volume, freezing, boiling, rho, cp, k, mu, h, s = eg.props(25.0, "volume", 0.5)
    assert mass == pytest.approx(0.5272704841435676)
    assert volume == pytest.approx(0.5)
    assert freezing == pytest.approx(-37.491)
    assert boiling == pytest.approx(107.636)
    assert (rho, cp, k, mu, h, s) == pytest.approx(
        (
            1064.7333959645464,
            3368.830673953867,
            0.3849307978678482,
            0.0034544592237238047,
            -187512.959,
            -289.31883,
        )
    )
    assert eg.prop(25.0, 0.5, "s") == pytest.approx(-289.31883)
    assert eg.prop(25.0, 0.5, "entropy") == pytest.approx(-289.31883)


def test_phase_invalid_returns_nan() -> None:
    water = compile_tp5_mixture(0.0)
    values = dict(zip(water.property_names, water.evaluate(101.0), strict=False))
    assert np.isnan(values["rho"])
