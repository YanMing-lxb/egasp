"""密度桥接原型的数值与状态约定。"""

import pytest

from egasp import compile_mixture, fb_props
from egasp import spreadsheet_bridge as bridge
from egasp.spreadsheet_bridge import (
    INVALID_ARGUMENT,
    OUT_OF_RANGE,
    SUCCESS,
    evaluate_density,
)


@pytest.mark.parametrize(
    ("kind", "fraction", "temp"),
    [(1, 0.5, 25), (1, 0.53, 27.5), (2, 0.524, 25), (1, 0.8, -35)],
)
def test_matches_scalar_core(kind, fraction, temp):
    volume = fraction if kind == 1 else fb_props(fraction, "mass")[1]
    status, value = evaluate_density(kind, fraction, temp)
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
    ],
)
def test_rejected_inputs(kind, fraction, temp, status):
    assert evaluate_density(kind, fraction, temp) == (status, None)


def test_reference_density_and_temperature_precision():
    assert evaluate_density(1, 0.5, 25) == (SUCCESS, 1071.11)
    assert evaluate_density(1, 0.5, 25.0000001) == (SUCCESS, 1071.11)
    status, value = evaluate_density(1, 0.5, 25.001)
    assert status == SUCCESS
    assert value == pytest.approx(compile_mixture(0.5).rho(25.001))
    assert value != 1071.11


def test_missing_mass_conversion_is_not_a_number(monkeypatch):
    monkeypatch.setattr(bridge, "fb_props", lambda *_: (0.5, None, None, None))
    assert evaluate_density(2, 0.5, 25) == (bridge.MISSING_DATA, None)
