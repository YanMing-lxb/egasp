"""公共契约回归：顺序/单位/相界/数据源隔离/表格桥接。"""

from __future__ import annotations

import math

import numpy as np
import pytest

from egasp import PROPERTY_NAMES, InvalidInputError, Mixture, PhaseStatus, PropertyOutOfRangeError
from egasp._datasets import get_dataset
from egasp.spreadsheet_bridge import ABI_VERSION, ABI_VERSION_CODE, BridgeStatus, evaluate_property


@pytest.mark.parametrize("dataset", ["tp5", "sr1"])
def test_dataset_rows_match_scalar_and_array(dataset: str) -> None:
    record = get_dataset(dataset)
    mix = Mixture(0.5, dataset=dataset)
    mass = mix.mass_fraction
    temps = np.array([10.0, 25.0, 40.0])
    bound = record.model.bind(mass)
    rows = bound.eval_rows_many(temps)
    assert rows.shape == (6, 3)
    for idx, name in enumerate(PROPERTY_NAMES):
        assert bound.eval_prop_scalar(name, 25.0) == pytest.approx(float(rows[idx, 1]), rel=1e-13, abs=1e-12)
    evaluated = mix.properties(temps)
    assert np.allclose(evaluated, rows, rtol=1e-13, atol=1e-12)
    state = mix.state(T=25.0)
    assert state.values == pytest.approx(tuple(rows[:, 1]), rel=1e-13, abs=1e-12)


def test_tp5_and_sr1_are_isolated_datasets() -> None:
    tp5 = Mixture(0.5, dataset="tp5")
    sr1 = Mixture(0.5, dataset="sr1")
    assert tp5.model_version != sr1.model_version
    assert tp5.state(T=25.0).rho != pytest.approx(sr1.state(T=25.0).rho, rel=1e-6)
    assert get_dataset("tp5").metadata["dataset"]["id"] == "egw.tp5"
    assert get_dataset("sr1").metadata["dataset"]["id"] == "egw.sr1"
    assert get_dataset("tp5") is not get_dataset("sr1")
    # 元数据只读，且两数据源保留各自覆盖/质量信息
    with pytest.raises(TypeError):
        get_dataset("tp5").metadata["dataset"]["id"] = "x"  # type: ignore[index]
    assert get_dataset("sr1").metadata["coverage"]["properties"]["rho"]
    assert "validity" in get_dataset("tp5").metadata


@pytest.mark.parametrize("dataset", ["tp5", "sr1"])
@pytest.mark.parametrize("coord", ["freezing", "boiling"])
def test_phase_boundary_one_sided_behavior(dataset: str, coord: str) -> None:
    mix = Mixture(0.5, dataset=dataset)
    boundary = getattr(mix, f"{coord}_point")
    assert boundary is not None
    delta = 1e-6
    if coord == "freezing":
        inside = boundary + delta
        outside = boundary - delta
    else:
        inside = boundary - delta
        outside = boundary + delta
    domain_lo, domain_hi = mix.model_temperature_range
    if not (domain_lo <= inside <= domain_hi):
        pytest.skip("边界落在数据温度域外")
    state = mix.state(T=inside)
    assert state.phase_status is PhaseStatus.SINGLE_PHASE
    assert all(math.isfinite(value) for value in state.values)
    assert mix.phase_status(inside) is PhaseStatus.SINGLE_PHASE
    with pytest.raises(PropertyOutOfRangeError):
        mix.state(T=outside)
    expected = (
        PhaseStatus.OUTSIDE_DOMAIN
        if not (domain_lo - 1e-9 <= outside <= domain_hi + 1e-9)
        else PhaseStatus.PHASE_INVALID
    )
    assert mix.phase_status(outside) is expected
    assert mix.in_valid_range(outside) is False


def test_reported_tp5_boundary_case_is_strict() -> None:
    """0.0445 vol% 冰点下方 1e-6°C：显式抛错，不返回 phase_invalid + NaN。"""
    mix = Mixture(0.0445)
    freezing = mix.freezing_point
    assert math.isfinite(freezing)
    assert mix.phase_status(freezing - 1e-6) is PhaseStatus.PHASE_INVALID
    with pytest.raises(PropertyOutOfRangeError):
        mix.state(T=freezing - 1e-6)
    state = mix.state(T=freezing + 1e-6)
    assert state.phase_status is PhaseStatus.SINGLE_PHASE
    assert all(math.isfinite(value) for value in state.values)


def test_tp5_known_values_and_mass_volume_conversion() -> None:
    water = Mixture(0.0)
    assert (water.freezing_point, water.boiling_point) == pytest.approx((0.0, 100.0), abs=1e-9)
    assert water.state(T=1.0).rho == pytest.approx(999.3518, abs=0.01)
    mix = Mixture(0.5)
    assert mix.mass_fraction == pytest.approx(0.5272704841435676, abs=1e-12)
    assert Mixture(mix.mass_fraction, fraction_type="mass").volume_fraction == pytest.approx(0.5, abs=1e-12)
    state = mix.state(T=25.0)
    assert state.mu < 0.01 and state.cp > 3000.0 and state.rho > 1000.0


def test_spreadsheet_bridge_status_codes_and_values() -> None:
    assert ABI_VERSION == "1.1"
    assert ABI_VERSION_CODE == 101
    status, value = evaluate_property(1, 1, 0.5, 25.0, 1)
    assert status is BridgeStatus.SUCCESS and value == pytest.approx(1064.7333959645473)
    assert evaluate_property(6, 1, 0.5, 25.0, 1) == (BridgeStatus.SUCCESS, pytest.approx(-289.31945874135585))
    assert evaluate_property(10, 1, 0.5, 25.0, 1) == (BridgeStatus.SUCCESS, pytest.approx(0.5272704841435676))
    assert evaluate_property(9, 1, 0.5, 25.0, 1) == (BridgeStatus.SUCCESS, pytest.approx(0.5))
    assert evaluate_property(99, 1, 0.5, 25.0, 1) == (BridgeStatus.INVALID_ARGUMENT, None)
    assert evaluate_property(1, 9, 0.5, 25.0, 1) == (BridgeStatus.INVALID_ARGUMENT, None)
    assert evaluate_property(1, 1, 0.5, 25.0, 9) == (BridgeStatus.INVALID_ARGUMENT, None)
    assert evaluate_property(1, 1, 0.5, 25.0, 1)[0] is BridgeStatus.SUCCESS
    assert evaluate_property(1, 1, 1.2, 25.0, 1) == (BridgeStatus.OUT_OF_RANGE, None)
    assert evaluate_property(1, 1, 0.5, 200.0, 1) == (BridgeStatus.OUT_OF_RANGE, None)
    assert evaluate_property(1, 1, 0.0, 101.0, 1) == (BridgeStatus.NOT_AVAILABLE, None)
    assert evaluate_property(1, 1, 0.5, float("nan"), 1) == (BridgeStatus.INVALID_ARGUMENT, None)
    # K 单位
    assert evaluate_property(1, 1, 0.5, 298.15, 2) == (BridgeStatus.SUCCESS, pytest.approx(1064.7333959645473))
    assert evaluate_property(1, 1, 0.5, 1.0, 2) == (BridgeStatus.OUT_OF_RANGE, None)
    assert BridgeStatus.INTERNAL_ERROR == 5


def test_bad_input_types_raise() -> None:
    mix = Mixture(0.5)
    with pytest.raises(InvalidInputError):
        mix.property("rho", True)
    with pytest.raises(InvalidInputError):
        mix.property("rho", "25")
    with pytest.raises(InvalidInputError):
        mix.properties(np.array(["25.0"]))
    with pytest.raises(InvalidInputError):
        mix.properties(np.array([25.0, float("inf")]))
    with pytest.raises(PropertyOutOfRangeError):
        mix.property("rho", 1000.0)
