"""原生表格桥接的数值与状态约定。"""

import pytest

import egasp.spreadsheet_bridge as bridge
from egasp import fb_props, props
from egasp.compiled import compile_tp5_mixture
from egasp.data.runtime_adapter import TP5Runtime
from egasp.exceptions import RuntimeDataError
from egasp.spreadsheet_bridge import (
    INTERNAL_ERROR,
    INVALID_ARGUMENT,
    NOT_AVAILABLE,
    OUT_OF_RANGE,
    SUCCESS,
    evaluate_property,
)


def _value(volume: float, prop: str, temp: float) -> float:
    cm = compile_tp5_mixture(volume)
    return float(dict(zip(cm.property_names, cm.evaluate(temp), strict=False))[prop])


@pytest.mark.parametrize(
    ("kind", "fraction", "temp"),
    [(1, 0.5, 25), (1, 0.53, 27.5), (2, 0.524, 25), (1, 0.8, -30)],
)
def test_matches_scalar_core(kind, fraction, temp):
    volume = fraction if kind == 1 else fb_props(fraction, "mass")[1]
    status, value = evaluate_property(1, kind, fraction, temp, 1)
    assert status == SUCCESS
    assert value == pytest.approx(_value(volume, "rho", temp), rel=1e-12, abs=1e-12)


@pytest.mark.parametrize(
    ("kind", "fraction", "temp", "status"),
    [
        (0, 0.5, 25, INVALID_ARGUMENT),
        (1, float("nan"), 25, INVALID_ARGUMENT),
        (1, 0.5, float("inf"), INVALID_ARGUMENT),
        (1, 1.01, 25, OUT_OF_RANGE),
        (1, 0.1, -50.1, OUT_OF_RANGE),
        (1, 0.8, 125.0000001, OUT_OF_RANGE),
        (2, 1.01, 25, OUT_OF_RANGE),
    ],
)
def test_rejected_inputs(kind, fraction, temp, status):
    assert evaluate_property(1, kind, fraction, temp, 1) == (status, None)


def test_mass_conversion_in_domain_accepted():
    status, value = evaluate_property(1, 2, 0.902, 25, 1)
    volume = TP5Runtime().volume_fraction(0.902)
    assert status == SUCCESS
    assert value == pytest.approx(_value(volume, "rho", 25), rel=1e-12, abs=1e-12)


def test_reference_density_and_temperature_precision():
    assert evaluate_property(1, 1, 0.5, 25, 1) == (SUCCESS, pytest.approx(_value(0.5, "rho", 25), rel=1e-12))
    status, value = evaluate_property(1, 1, 0.5, 25.0000001, 1)
    assert status == SUCCESS
    assert value == pytest.approx(_value(0.5, "rho", 25.0000001), rel=1e-12)
    assert value != _value(0.5, "rho", 25)
    status, value = evaluate_property(1, 1, 0.5, 25.001, 1)
    assert status == SUCCESS
    assert value == pytest.approx(_value(0.5, "rho", 25.001))
    assert value != _value(0.5, "rho", 25)


@pytest.mark.parametrize(
    ("prop", "fraction", "temp"), [(1, 0.0, 101.0), (5, 0.0, 101.0), (2, 0.0, 102.0), (10, 0.0, 101.0)]
)
def test_phase_invalid_cell_returns_not_available(prop, fraction, temp):
    """相态无效格不能以 SUCCESS + NaN 穿透到 Excel/VBA，必须映射为 #N/A。"""
    assert evaluate_property(prop, 1, fraction, temp, 1) == (NOT_AVAILABLE, None)


@pytest.mark.parametrize(("kind", "fraction"), [(1, 0.5), (1, 0.53), (2, 0.53)])
@pytest.mark.parametrize("temperature", [0, 25, 27.5, 105])
@pytest.mark.parametrize(("unit", "offset"), [(1, 0), (2, 273.15)])
def test_all_properties_against_python(kind, fraction, temperature, unit, offset):
    mass, volume, freezing, boiling, rho, cp, k, mu, h, s = props(
        temperature, "volume" if kind == 1 else "mass", fraction
    )
    reference = (rho, cp, h, k, mu, freezing + offset, boiling + offset, mass, volume, s)
    for prop, expected in enumerate(reference, start=1):
        status, value = evaluate_property(prop, kind, fraction, temperature + offset, unit)
        assert status == SUCCESS
        assert value == pytest.approx(expected, abs=1e-12, rel=1e-12)


def test_property_ranges_and_invalid_property_number():
    assert evaluate_property(1, 1, 0.8, -30, 1)[0] == SUCCESS
    assert evaluate_property(1, 1, 0.8, 238.15, 2)[0] == SUCCESS
    assert evaluate_property(4, 1, 0.8, -30, 1) == (SUCCESS, pytest.approx(_value(0.8, "k", -30), rel=1e-12))
    # 冰点/沸点/浓度换算不依赖温度：即使温度远超热物性有效域也应返回正确结果。
    freezing = props(25.0, "volume", 0.5)[2]
    assert evaluate_property(6, 1, 0.5, 187.15, 2) == (SUCCESS, pytest.approx(freezing + 273.15, abs=1e-12))
    assert evaluate_property(6, 1, 0.5, 999.0, 1) == (SUCCESS, pytest.approx(freezing, abs=1e-12))
    assert evaluate_property(8, 1, 0.5, 999.0, 1) == (SUCCESS, pytest.approx(0.5272704841435676, abs=1e-12))
    assert evaluate_property(9, 2, 0.5272704841435676, 999.0, 1) == (SUCCESS, pytest.approx(0.5, abs=1e-12))
    # 非有限温度仍视为非法参数。
    assert evaluate_property(6, 1, 0.5, float("nan"), 1) == (INVALID_ARGUMENT, None)
    assert evaluate_property(10, 1, 0.5, 25, 1) == (SUCCESS, pytest.approx(_value(0.5, "s", 25), rel=1e-12))
    assert evaluate_property(10, 2, 0.5272704841435676, 25, 1)[1] == pytest.approx(-289.31945874135545)
    assert evaluate_property(11, 1, 0.5, 25, 1) == (INVALID_ARGUMENT, None)
    assert evaluate_property(1, 1, 0.5, 25, 0) == (INVALID_ARGUMENT, None)


def test_phase_point_without_value_returns_not_available(monkeypatch):
    class FakeRuntime:
        def mass_fraction(self, fraction):
            return fraction

        def volume_fraction(self, fraction):
            return fraction

        def phase_limits(self, volume):
            return float("nan"), float("nan")

    monkeypatch.setattr(bridge, "get_runtime", lambda dataset="tp5": FakeRuntime())
    assert evaluate_property(6, 1, 0.5, 25, 1) == (NOT_AVAILABLE, None)
    assert evaluate_property(7, 1, 0.5, 25, 1) == (NOT_AVAILABLE, None)


def test_runtime_data_error_returns_internal(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeDataError("corrupt payload")

    monkeypatch.setattr(bridge, "get_runtime", boom)
    assert evaluate_property(6, 1, 0.5, 25, 1) == (INTERNAL_ERROR, None)


def test_unexpected_exception_returns_internal(monkeypatch):
    def boom(*args, **kwargs):
        raise KeyError("missing node")

    monkeypatch.setattr(bridge, "compile_tp5_mixture", boom)
    assert evaluate_property(1, 1, 0.5, 25, 1) == (INTERNAL_ERROR, None)
