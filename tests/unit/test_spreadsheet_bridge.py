"""原生表格桥接的数值与状态约定。"""

import pytest

from egasp import compile_mixture, fb_props, props
from egasp import spreadsheet_bridge as bridge
from egasp.spreadsheet_bridge import (
    INVALID_ARGUMENT,
    OUT_OF_RANGE,
    SUCCESS,
    evaluate_property,
)


@pytest.mark.parametrize(
    ("kind", "fraction", "temp"),
    [(1, 0.5, 25), (1, 0.53, 27.5), (2, 0.524, 25), (1, 0.8, -35)],
)
def test_matches_scalar_core(kind, fraction, temp):
    volume = fraction if kind == 1 else fb_props(fraction, "mass")[1]
    status, value = evaluate_property(1, kind, fraction, temp, 1)
    assert status == SUCCESS
    assert value == pytest.approx(compile_mixture(volume).rho(temp), rel=1e-12, abs=1e-12)


@pytest.mark.parametrize(
    ("kind", "fraction", "temp", "status"),
    [
        (0, 0.5, 25, INVALID_ARGUMENT),
        (1, float("nan"), 25, INVALID_ARGUMENT),
        (1, 0.5, float("inf"), INVALID_ARGUMENT),
        (1, 0.91, 25, OUT_OF_RANGE),
        (1, 0.1, -35, OUT_OF_RANGE),
        (1, 0.8, 125.0000001, OUT_OF_RANGE),
        (2, 0.10, 25, OUT_OF_RANGE),
    ],
)
def test_rejected_inputs(kind, fraction, temp, status):
    assert evaluate_property(1, kind, fraction, temp, 1) == (status, None)


def test_mass_conversion_in_domain_accepted():
    # 质量 0.902 → 体积 0.89912，在五物性体积域内
    status, value = evaluate_property(1, 2, 0.902, 25, 1)
    assert status == SUCCESS
    assert value == pytest.approx(compile_mixture(0.89912).rho(25), rel=1e-12, abs=1e-12)


def test_reference_density_and_temperature_precision():
    assert evaluate_property(1, 1, 0.5, 25, 1) == (SUCCESS, 1071.11)
    assert evaluate_property(1, 1, 0.5, 25.0000001, 1) == (SUCCESS, 1071.11)
    status, value = evaluate_property(1, 1, 0.5, 25.001, 1)
    assert status == SUCCESS
    assert value == pytest.approx(compile_mixture(0.5).rho(25.001))
    assert value != 1071.11


def test_missing_mass_conversion_is_not_a_number(monkeypatch):
    monkeypatch.setattr(bridge, "fb_props", lambda *_: (0.5, None, None, None))
    assert evaluate_property(1, 2, 0.5, 25, 1) == (bridge.MISSING_DATA, None)


@pytest.mark.parametrize(("kind", "fraction"), [(1, 0.5), (1, 0.53), (2, 0.53)])
@pytest.mark.parametrize("temperature", [0, 25, 27.5, 125])
@pytest.mark.parametrize(("unit", "offset"), [(1, 0), (2, 273.15)])
def test_all_properties_against_python(kind, fraction, temperature, unit, offset):
    mass, volume, freezing, boiling, rho, cp, k, mu, h = props(
        temperature, "volume" if kind == 1 else "mass", fraction
    )
    reference = (rho, cp, h, k, mu, freezing + offset, boiling + offset, mass, volume)
    for prop, expected in enumerate(reference, start=1):
        status, value = evaluate_property(prop, kind, fraction, temperature + offset, unit)
        assert status == SUCCESS
        assert value == pytest.approx(expected, abs=1e-12, rel=1e-12)


def test_property_ranges_and_invalid_property_number():
    assert evaluate_property(1, 1, 0.8, -35, 1)[0] == SUCCESS
    assert evaluate_property(1, 1, 0.8, 238.15, 2)[0] == SUCCESS
    assert evaluate_property(4, 1, 0.8, -35, 1) == (OUT_OF_RANGE, None)
    assert evaluate_property(6, 1, 0.5, 238.1499999, 2) == (OUT_OF_RANGE, None)
    assert evaluate_property(10, 1, 0.5, 25, 1) == (INVALID_ARGUMENT, None)
    assert evaluate_property(1, 1, 0.5, 25, 0) == (INVALID_ARGUMENT, None)
