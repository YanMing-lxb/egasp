"""公共契约回归：顺序/单位/相界/数据源隔离/表格桥接。"""

from __future__ import annotations

import math

import numpy as np
import pytest

from egasp import PROPERTY_NAMES, InvalidInputError, Mixture, PropertyOutOfRangeError
from egasp.kernel import get_kernel
from egasp.spreadsheet_bridge import (
    INTERNAL_ERROR,
    INVALID_ARGUMENT,
    NOT_AVAILABLE,
    OUT_OF_RANGE,
    SUCCESS,
    evaluate_property,
)


@pytest.mark.parametrize("dataset", ["tp5", "sr1"])
def test_kernel_rows_match_scalar_and_array(dataset: str) -> None:
    kernel = get_kernel(dataset)
    mix = Mixture(0.5, dataset=dataset)
    mass = mix.mass_fraction
    temps = np.array([10.0, 25.0, 40.0])
    bound = kernel.model.bind(mass)
    rows = bound.eval_rows_many(temps)
    assert rows.shape == (6, 3)
    for idx, name in enumerate(PROPERTY_NAMES):
        assert bound.eval_prop_scalar(name, 25.0) == pytest.approx(float(rows[idx, 1]), rel=1e-13, abs=1e-12)
    evaluated = mix.evaluate(temps)
    assert np.allclose(evaluated, rows, rtol=1e-13, atol=1e-12)
    state = mix.state(T=25.0)
    assert state.props == pytest.approx(tuple(rows[:, 1]), rel=1e-13, abs=1e-12)


def test_tp5_and_sr1_are_isolated_datasets() -> None:
    tp5 = Mixture(0.5, dataset="tp5")
    sr1 = Mixture(0.5, dataset="sr1")
    assert tp5.model_version != sr1.model_version
    assert tp5.state(T=25.0).rho != pytest.approx(sr1.state(T=25.0).rho, rel=1e-6)
    assert get_kernel("tp5").metadata["dataset"]["id"] == "egw.tp5"
    assert get_kernel("sr1").metadata["dataset"]["id"] == "egw.sr1"
    assert get_kernel("tp5") is not get_kernel("sr1")
    # 元数据只读，且两数据源保留各自覆盖/质量信息
    with pytest.raises(TypeError):
        get_kernel("tp5").metadata["dataset"]["id"] = "x"  # type: ignore[index]
    assert get_kernel("sr1").metadata["coverage"]["properties"]["rho"]
    assert "validity" in get_kernel("tp5").metadata


@pytest.mark.parametrize("dataset", ["tp5", "sr1"])
@pytest.mark.parametrize("coord", ["freezing", "boiling"])
def test_phase_boundary_one_sided_behavior(dataset: str, coord: str) -> None:
    mix = Mixture(0.5, dataset=dataset)
    boundary = getattr(mix.state(T=25.0), coord)
    assert boundary is not None
    delta = 1e-6
    if coord == "freezing":
        inside = boundary + delta
        outside = boundary - delta
    else:
        inside = boundary - delta
        outside = boundary + delta
    if not (mix.temperature_domain[0] <= inside <= mix.temperature_domain[1]):
        pytest.skip("边界落在数据温度域外")
    state = mix.state(T=inside)
    assert state.phase == "single_phase"
    assert all(math.isfinite(value) for value in state.props)
    assert mix.phase(inside) == "single_phase"
    with pytest.raises(PropertyOutOfRangeError):
        mix.state(T=outside)
    expected = (
        "outside_domain"
        if not (mix.temperature_domain[0] - 1e-9 <= outside <= mix.temperature_domain[1] + 1e-9)
        else "phase_invalid"
    )
    assert mix.phase(outside) == expected
    assert mix.in_range(outside) is False


def test_reported_tp5_boundary_case_is_strict() -> None:
    """0.0445 vol% 冰点下方 1e-6°C：旧实现返回 phase_invalid + NaN，新实现显式抛错。"""
    mix = Mixture(0.0445)
    freezing = mix.phase_limits[0]
    assert freezing is not None and math.isfinite(freezing)
    assert mix.phase(freezing - 1e-6) == "phase_invalid"
    with pytest.raises(PropertyOutOfRangeError):
        mix.state(T=freezing - 1e-6)
    state = mix.state(T=freezing + 1e-6)
    assert state.phase == "single_phase"
    assert all(math.isfinite(value) for value in state.props)


def test_tp5_known_values_and_mass_volume_conversion() -> None:
    water = Mixture(0.0)
    assert water.phase_limits == pytest.approx((0.0, 100.0), abs=1e-9)
    assert water.state(T=1.0).rho == pytest.approx(999.3518, abs=0.01)
    mix = Mixture(0.5)
    assert mix.mass_fraction == pytest.approx(0.5272704841435676, abs=1e-12)
    assert Mixture(mix.mass_fraction, fraction_type="mass").volume_fraction == pytest.approx(0.5, abs=1e-12)
    state = mix.state(T=25.0)
    assert state.mu < 0.01 and state.cp > 3000.0 and state.rho > 1000.0


def test_spreadsheet_bridge_status_codes_and_values() -> None:
    status, value = evaluate_property(1, 1, 0.5, 25.0, 1)
    assert status == SUCCESS and value == pytest.approx(1064.7333959645473)
    assert evaluate_property(6, 1, 0.5, 25.0, 1)[0] == SUCCESS
    assert evaluate_property(8, 1, 0.5, 25.0, 1) == (SUCCESS, pytest.approx(0.5272704841435676))
    assert evaluate_property(9, 1, 0.5, 25.0, 1) == (SUCCESS, pytest.approx(0.5))
    assert evaluate_property(99, 1, 0.5, 25.0, 1) == (INVALID_ARGUMENT, None)
    assert evaluate_property(1, 9, 0.5, 25.0, 1) == (INVALID_ARGUMENT, None)
    assert evaluate_property(1, 1, 0.5, 25.0, 9) == (INVALID_ARGUMENT, None)
    assert evaluate_property(1, 1, 0.5, 25.0, 1)[0] == SUCCESS
    assert evaluate_property(1, 1, 1.2, 25.0, 1) == (OUT_OF_RANGE, None)
    assert evaluate_property(1, 1, 0.5, 200.0, 1) == (OUT_OF_RANGE, None)
    assert evaluate_property(1, 1, 0.0, 101.0, 1) == (NOT_AVAILABLE, None)
    assert evaluate_property(1, 1, 0.5, float("nan"), 1) == (INVALID_ARGUMENT, None)
    # K 单位
    assert evaluate_property(1, 1, 0.5, 298.15, 2) == (SUCCESS, pytest.approx(1064.7333959645473))
    assert evaluate_property(1, 1, 0.5, 1.0, 2) == (OUT_OF_RANGE, None)
    assert INTERNAL_ERROR == 5


def test_bad_input_types_raise() -> None:
    mix = Mixture(0.5)
    with pytest.raises(InvalidInputError):
        mix.prop("rho", True)
    with pytest.raises(InvalidInputError):
        mix.prop("rho", "25")
    with pytest.raises(InvalidInputError):
        mix.evaluate(np.array(["25.0"]))
    with pytest.raises(InvalidInputError):
        mix.evaluate(np.array([25.0, float("inf")]))
    with pytest.raises(PropertyOutOfRangeError):
        mix.prop("rho", 1000.0)
