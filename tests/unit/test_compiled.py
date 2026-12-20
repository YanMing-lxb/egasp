"""TP5 固定浓度视图与 EGASP 公共入口的回归测试。"""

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
from egasp.data.runtime_adapter import TP5Runtime
from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError


@pytest.fixture(scope="module")
def eg() -> EGASP:
    return EGASP()


@pytest.fixture(scope="module")
def cm50() -> CompiledMixture:
    return compile_tp5_mixture(0.5)


def test_names_and_shape(cm50: CompiledMixture) -> None:
    assert cm50.property_names == ("rho", "mu", "cp", "k", "h", "s")
    assert cm50.dataset == "tp5"
    assert cm50.volume_fraction == 0.5
    assert cm50.evaluate(25.0).shape == (6,)


def test_lru_cache_identity() -> None:
    assert compile_tp5_mixture(0.5) is compile_tp5_mixture(0.5)
    assert compile_tp5_mixture(0.33) is not compile_tp5_mixture(0.5)


def test_clear_runtime_cache_rebuilds() -> None:
    first = get_runtime("tp5")
    clear_runtime_cache()
    second = get_runtime("tp5")
    assert second is not first
    assert second.metadata["version"] == "0.1.16"


def test_evaluate_shapes(cm50: CompiledMixture) -> None:
    assert cm50.evaluate(25.0).shape == (6,)
    assert cm50.evaluate(np.array([0.0, 25.0, 50.0])).shape == (6, 3)
    assert cm50.evaluate(np.array([[0.0, 25.0], [50.0, 80.0]])).shape == (6, 2, 2)
    values = dict(zip(cm50.property_names, cm50.evaluate(25.0), strict=False))
    assert values["rho"] == pytest.approx(1064.7333959645464)
    assert values["mu"] == pytest.approx(0.0034544592237238047)
    assert values["cp"] > 3000
    # 总表 h/s 以 25 °C 环境参考态叠加离线绝对基准 h0/s0（非置零）。
    assert values["h"] == pytest.approx(-187512.95765073207)
    assert values["s"] == pytest.approx(-289.31945874135545)


@pytest.mark.parametrize("prop", ["rho", "mu", "cp", "k", "h", "s"])
def test_single_property_methods(cm50: CompiledMixture, prop: str) -> None:
    scalar = getattr(cm50, prop)(25.0)
    array = getattr(cm50, prop)(np.array([10.0, 25.0, 50.0]))
    assert isinstance(scalar, float)
    assert array.shape == (3,)
    assert np.isfinite(array).all()


def test_arbitrary_volume_matches_runtime_at() -> None:
    runtime = TP5Runtime()
    cm = compile_tp5_mixture(0.33)
    values = dict(zip(cm.property_names, cm.evaluate(25.0), strict=False))
    at = runtime.at(0.33, 25.0)
    for name in cm.property_names:
        assert values[name] == pytest.approx(at[name], rel=1e-13, abs=1e-13)


def test_volume_range_rejected() -> None:
    with pytest.raises(PropertyOutOfRangeError):
        compile_tp5_mixture(-0.01)
    with pytest.raises(PropertyOutOfRangeError):
        compile_tp5_mixture(1.01)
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
    assert np.isfinite(water.evaluate(1.0)).all()
    assert np.isnan(water.evaluate(101.0)).all()


def test_egasp_prop_array_and_kelvin(eg: EGASP) -> None:
    temps = np.array([0.0, 25.0, 50.0, 80.0])
    actual = eg.prop(temps, 0.5, "rho")
    expected = dict(
        zip(compile_tp5_mixture(0.5).property_names, compile_tp5_mixture(0.5).evaluate(temps), strict=False)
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
            0.3846166045226446,
            0.0034544592237238047,
            -187512.95765073207,
            -289.31945874135545,
        )
    )
    assert eg.prop(25.0, 0.5, "s") == pytest.approx(-289.31945874135545)
    assert eg.prop(25.0, 0.5, "entropy") == pytest.approx(-289.31945874135545)


@pytest.mark.parametrize("bad", ["25", True, [True], np.array(["25"]), 25 + 1j])
def test_compiled_temperature_type_guards(cm50: CompiledMixture, bad: object) -> None:
    """CompiledMixture 的数组/标量入口同样拒绝字符串、布尔与复数温度。"""
    with pytest.raises(InvalidInputError):
        cm50.evaluate(bad)
    with pytest.raises(InvalidInputError):
        cm50.to_dict(bad)
    with pytest.raises(InvalidInputError):
        cm50.prop("rho", bad)


def test_phase_invalid_returns_nan() -> None:
    water = compile_tp5_mixture(0.0)
    values = dict(zip(water.property_names, water.evaluate(101.0), strict=False))
    assert np.isnan(values["rho"])
