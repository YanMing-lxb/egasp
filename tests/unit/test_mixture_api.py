"""egasp 0.3.5 公共 API 契约测试：Mixture / State / Property / PhaseStatus。"""

from __future__ import annotations

import dataclasses
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import egasp
from egasp import (
    PROPERTY_INDEX,
    PROPERTY_NAMES,
    PROPERTY_UNITS,
    InvalidInputError,
    Mixture,
    PhaseStatus,
    Property,
    PropertyOutOfRangeError,
    State,
)
from egasp._datasets import Dataset, clear_dataset_cache, get_dataset
from egasp._model import Model, decode_module

EXPECTED_AT_50_25 = {
    "rho": 1064.7333959645473,
    "cp": 3368.830673953861,
    "k": 0.3846166045226447,
    "mu": 0.003454459223723811,
    "h": -187512.95765073202,
    "s": -289.31945874135585,
}


def test_public_exports_are_minimal_and_no_legacy_api() -> None:
    assert egasp.PROPERTY_NAMES == ("rho", "cp", "k", "mu", "h", "s")
    assert PROPERTY_INDEX == {name: index for index, name in enumerate(PROPERTY_NAMES)}
    assert [(member.name, member.value, member.row) for member in Property] == [
        ("RHO", "rho", 0),
        ("CP", "cp", 1),
        ("K", "k", 2),
        ("MU", "mu", 3),
        ("H", "h", 4),
        ("S", "s", 5),
    ]
    assert [(member.name, member.value) for member in PhaseStatus] == [
        ("SINGLE_PHASE", "single_phase"),
        ("PHASE_INVALID", "phase_invalid"),
        ("OUTSIDE_DOMAIN", "outside_domain"),
    ]
    for legacy in (
        "prop",
        "props",
        "fb_props",
        "EGASP",
        "CompiledMixture",
        "compile_mixture",
        "compile_tp5_mixture",
        "compile_sr1_mixture",
        "TP5Runtime",
        "SR1Runtime",
        "RHO",
        "CP",
        "H",
        "K",
        "MU",
        "S",
        "Kernel",
        "get_kernel",
        "clear_kernel_cache",
    ):
        assert not hasattr(egasp, legacy), f"legacy API {legacy} must be removed"
    assert egasp.__all__ == [
        "EGASPError",
        "InvalidInputError",
        "Mixture",
        "PROPERTY_INDEX",
        "PROPERTY_NAMES",
        "PROPERTY_UNITS",
        "PhaseStatus",
        "Property",
        "PropertyOutOfRangeError",
        "RuntimeDataError",
        "State",
        "__version__",
        "main",
    ]
    assert egasp.__version__ == "0.3.5"
    with pytest.raises(TypeError):
        PROPERTY_INDEX["rho"] = 99  # type: ignore[index]
    with pytest.raises(TypeError):
        PROPERTY_UNITS["rho"] = "x"  # type: ignore[index]


def test_import_egasp_is_lightweight() -> None:
    repo_src = Path(__file__).resolve().parents[2] / "src"
    code = (
        f"import sys; sys.path.insert(0, r'{repo_src}'); import egasp; "
        "assert 'numpy' not in sys.modules; assert 'rich' not in sys.modules; "
        "assert 'egasp.data._egw_tp5' not in sys.modules"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_mixture_defaults_mass_conversion_and_domain() -> None:
    mix = Mixture(0.5)
    assert mix.dataset == "tp5"
    assert mix.model_version == "0.1.17"
    assert mix.temperature_unit == "C"
    assert mix.volume_fraction == 0.5
    assert mix.mass_fraction == pytest.approx(0.5272704841435676, abs=1e-12)
    assert mix.freezing_point == pytest.approx(-37.491, abs=1e-9)
    assert mix.boiling_point == pytest.approx(107.636, abs=1e-9)
    assert mix.valid_range == pytest.approx((-37.491, 107.636), abs=1e-9)
    assert mix.model_temperature_range == (-50.0, 125.0)
    assert mix.metadata["dataset"]["id"] == "egw.tp5"
    assert mix.reference_pressure_kpa == pytest.approx(101.325)
    assert "Mixture(" in repr(mix)
    assert "temperature_unit='C'" in repr(mix)
    for removed in ("temp_unit", "evaluate", "prop", "phase", "in_range", "temperature_domain", "phase_limits"):
        assert not hasattr(mix, removed), removed

    by_mass = Mixture(0.5272704841435676, fraction_type="mass")
    assert by_mass.volume_fraction == pytest.approx(0.5, abs=1e-12)
    assert by_mass.mass_fraction == pytest.approx(0.5272704841435676, abs=1e-12)

    kelvin = Mixture(0.5, temperature_unit="K")
    assert kelvin.temperature_unit == "K"
    assert kelvin.valid_range == pytest.approx((235.659, 380.786), abs=1e-9)
    assert kelvin.model_temperature_range == pytest.approx((223.15, 398.15), abs=1e-9)
    assert kelvin.freezing_point == pytest.approx(-37.491 + 273.15, abs=1e-9)


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        ({"fraction_type": "foo"}, InvalidInputError),
        ({"dataset": "unknown"}, InvalidInputError),
        ({"temperature_unit": "F"}, InvalidInputError),
    ],
)
def test_mixture_rejects_invalid_options(kwargs, error) -> None:
    with pytest.raises(error):
        Mixture(0.5, **kwargs)


def test_mixture_rejects_old_temperature_unit_keyword() -> None:
    with pytest.raises(TypeError):
        Mixture(0.5, temp_unit="K")  # type: ignore[call-arg]


@pytest.mark.parametrize("bad", [-0.01, 1.01, float("nan"), float("inf"), True, "0.5", None])
def test_mixture_rejects_bad_concentration(bad) -> None:
    with pytest.raises((InvalidInputError, PropertyOutOfRangeError)):
        Mixture(bad)


def test_sr1_coverage_and_dataset_behavior() -> None:
    mix = Mixture(0.5, dataset="sr1")
    assert mix.dataset == "sr1"
    assert mix.model_version == "0.1.6"
    assert all(math.isfinite(x) for x in (mix.freezing_point, mix.boiling_point))
    assert mix.valid_range[0] < mix.valid_range[1]
    state = mix.state(T=25.0)
    assert state.dataset == "sr1"
    with pytest.raises(PropertyOutOfRangeError):
        Mixture(0.05, dataset="sr1")
    with pytest.raises(PropertyOutOfRangeError):
        Mixture(0.95, dataset="sr1")
    # 浓度换算边界可正常构造
    Mixture(0.1, dataset="sr1")
    Mixture(0.9, dataset="sr1")


def test_tp5_pure_water_and_pure_eg_are_valid() -> None:
    water = Mixture(0.0)
    assert (water.freezing_point, water.boiling_point) == pytest.approx((0.0, 100.0), abs=1e-9)
    state = water.state(T=1.0)
    assert state.rho == pytest.approx(999.3518, abs=0.01)
    eg = Mixture(1.0)
    assert math.isfinite(eg.mass_fraction)
    assert eg.state(T=25.0).rho > 1000.0


def test_properties_scalar_and_array_layout() -> None:
    mix = Mixture(0.5)
    scalar = mix.properties(25.0)
    assert isinstance(scalar, np.ndarray)
    assert scalar.shape == (6,)
    assert scalar.dtype == np.float64
    assert scalar.flags.c_contiguous
    for value, name in zip(scalar, PROPERTY_NAMES, strict=True):
        assert value == pytest.approx(EXPECTED_AT_50_25[name], rel=1e-13, abs=1e-12)

    temps = np.array([[10.0, 25.0, 60.0], [0.0, 30.0, 80.0]])
    rows = mix.properties(temps)
    assert rows.shape == (6, 2, 3)
    assert rows.flags.c_contiguous
    assert rows.dtype == np.float64
    assert rows[:, 0, 1] == pytest.approx(scalar, rel=1e-13, abs=1e-12)
    assert mix.properties(np.array(25.0)).shape == (6,)
    assert mix.properties([]).shape == (6, 0)

    subset = mix.properties(temps, names=("rho", "cp", "mu"))
    assert subset.shape == (3, 2, 3)
    assert subset.flags.c_contiguous
    for index, name in enumerate(("rho", "cp", "mu")):
        assert subset[index] == pytest.approx(rows[PROPERTY_NAMES.index(name)])
    assert mix.properties(25.0, names="rho") == pytest.approx(np.array([scalar[0]]))
    assert mix.properties([], names=("rho", "h")).shape == (2, 0)
    # 物性顺序是公共契约：rho, cp, k, mu, h, s
    assert [EXPECTED_AT_50_25[name] for name in PROPERTY_NAMES] == pytest.approx(list(scalar), rel=1e-13)


def test_property_scalar_array_and_errors() -> None:
    mix = Mixture(0.5)
    assert mix.property("rho", 25.0) == pytest.approx(EXPECTED_AT_50_25["rho"])
    assert mix.property("s", np.array(25.0)) == pytest.approx(EXPECTED_AT_50_25["s"])
    temps = np.array([10.0, 25.0, 60.0])
    values = mix.property("rho", temps)
    assert isinstance(values, np.ndarray) and values.shape == (3,)
    assert values[1] == pytest.approx(EXPECTED_AT_50_25["rho"])
    assert mix.property("rho", []).shape == (0,)

    # 旧别名不再接受
    with pytest.raises(InvalidInputError):
        mix.property("density", 25.0)
    with pytest.raises(InvalidInputError):
        mix.property("foo", 25.0)
    with pytest.raises(InvalidInputError):
        mix.property("rho", float("nan"))
    with pytest.raises(InvalidInputError):
        mix.property("rho", ["25.0"])
    with pytest.raises(PropertyOutOfRangeError):
        mix.property("rho", 120.0)
    with pytest.raises(PropertyOutOfRangeError):
        mix.properties(np.array([25.0, 200.0]))
    with pytest.raises(PropertyOutOfRangeError):
        mix.property("rho", -40.0)


def test_boundary_and_unit_consistency() -> None:
    mix = Mixture(0.5)
    lo, hi = mix.valid_range
    assert math.isfinite(float(mix.property("rho", lo)))
    assert math.isfinite(float(mix.property("rho", hi)))
    with pytest.raises(PropertyOutOfRangeError):
        mix.property("rho", hi + 1e-6)
    kelvin = Mixture(0.5, temperature_unit="K")
    c_state = mix.state(T=25.0)
    k_state = kelvin.state(T=298.15)
    for name in PROPERTY_NAMES:
        assert getattr(c_state, name) == pytest.approx(getattr(k_state, name), rel=1e-13, abs=1e-12)
    assert k_state.temperature == 298.15
    assert k_state.temperature_unit == "K"
    assert k_state.valid_min == pytest.approx(c_state.valid_min + 273.15, abs=1e-12)
    assert k_state.valid_max == pytest.approx(c_state.valid_max + 273.15, abs=1e-12)
    assert float(kelvin.property("rho", 298.15)) == pytest.approx(c_state.rho)
    assert kelvin.freezing_point == pytest.approx(mix.freezing_point + 273.15, abs=1e-12)
    assert kelvin.boiling_point == pytest.approx(mix.boiling_point + 273.15, abs=1e-12)
    with pytest.raises(PropertyOutOfRangeError):
        kelvin.property("rho", 25.0)  # 25 K 远低于有效域


def test_state_temperature_path_and_fields() -> None:
    mix = Mixture(0.5)
    state = mix.state(T=25.0)
    assert isinstance(state, State)
    assert [field.name for field in dataclasses.fields(State)] == [
        "dataset",
        "model_version",
        "temperature_unit",
        "temperature",
        "mass_fraction",
        "volume_fraction",
        "valid_min",
        "valid_max",
        "phase_status",
        "rho",
        "cp",
        "k",
        "mu",
        "h",
        "s",
    ]
    assert state.temperature == 25.0
    assert state.phase_status is PhaseStatus.SINGLE_PHASE
    assert state.values == (state.rho, state.cp, state.k, state.mu, state.h, state.s)
    assert state.derived()["pr"] == pytest.approx(state.cp * state.mu / state.k)
    for removed in ("T", "phase", "property_names", "props", "as_dict", "__getitem__"):
        assert not hasattr(state, removed), removed
    payload = state.to_dict()
    assert list(payload)[-6:] == list(PROPERTY_NAMES)
    assert list(payload)[-6:] == ["rho", "cp", "k", "mu", "h", "s"]
    assert payload["phase_status"] is PhaseStatus.SINGLE_PHASE


def test_state_from_h_and_s_roundtrip() -> None:
    mix = Mixture(0.5)
    base = mix.state(T=25.0)
    from_h = mix.state(h=base.h)
    from_s = mix.state(s=base.s)
    assert from_h.temperature == pytest.approx(25.0, abs=1e-9)
    assert from_s.temperature == pytest.approx(25.0, abs=1e-9)
    assert from_h.h == pytest.approx(base.h, rel=1e-12, abs=1e-9)
    assert from_s.s == pytest.approx(base.s, rel=1e-12, abs=1e-9)
    assert from_h.phase_status is PhaseStatus.SINGLE_PHASE
    with pytest.raises(InvalidInputError):
        mix.state()
    with pytest.raises(InvalidInputError):
        mix.state(T=25.0, h=base.h)
    with pytest.raises(InvalidInputError):
        mix.state(h=float("nan"))
    with pytest.raises(PropertyOutOfRangeError):
        mix.state(h=base.h * 100.0)


def test_phase_status_scalar_and_array() -> None:
    mix = Mixture(0.5)
    assert mix.phase_status(25.0) is PhaseStatus.SINGLE_PHASE
    assert mix.phase_status(mix.valid_range[1] + 1e-6) is PhaseStatus.PHASE_INVALID
    assert mix.phase_status(-100.0) is PhaseStatus.OUTSIDE_DOMAIN
    arr = mix.phase_status(np.array([-100.0, 0.0, 25.0, 120.0]))
    assert list(arr) == [
        PhaseStatus.OUTSIDE_DOMAIN,
        PhaseStatus.SINGLE_PHASE,
        PhaseStatus.SINGLE_PHASE,
        PhaseStatus.PHASE_INVALID,
    ]
    assert arr.dtype == object
    assert mix.in_valid_range(25.0) is True
    assert mix.in_valid_range(mix.valid_range[1] + 1e-6) is False
    assert list(mix.in_valid_range(np.array([-100.0, 25.0, 120.0]))) == [False, True, False]
    assert mix.phase_status(np.array(25.0)) is PhaseStatus.SINGLE_PHASE
    assert mix.in_valid_range(np.array(25.0)) is True
    with pytest.raises(InvalidInputError):
        mix.phase_status(float("nan"))
    with pytest.raises(InvalidInputError):
        mix.in_valid_range(float("nan"))


def test_sr1_phase_and_coverage_are_consistent() -> None:
    mix = Mixture(0.1, dataset="sr1")
    assert mix.model_temperature_range == (-35.0, 125.0)
    assert mix.freezing_point < 0.0 < mix.boiling_point
    assert mix.valid_range[0] == pytest.approx(0.0, abs=1e-12)
    assert mix.phase_status(-2.0) is PhaseStatus.PHASE_INVALID
    assert mix.in_valid_range(-2.0) is False
    with pytest.raises(PropertyOutOfRangeError):
        mix.property("rho", -2.0)
    state = mix.state(T=0.0)
    assert state.valid_min == pytest.approx(mix.valid_range[0])
    assert state.valid_max == pytest.approx(mix.valid_range[1])
    assert not hasattr(state, "freezing_point")
    assert not hasattr(state, "boiling_point")
    # 50 vol% 时模型温度域下界 -35 °C 高于物理冰点 -37 °C
    mid = Mixture(0.5, dataset="sr1")
    assert mid.freezing_point == pytest.approx(-37.0, abs=1e-9)
    assert mid.valid_range[0] == pytest.approx(-35.0, abs=1e-12)
    assert mid.state(T=25.0).valid_min == pytest.approx(-35.0, abs=1e-12)


@pytest.mark.parametrize("dataset", ["tp5", "sr1"])
@pytest.mark.parametrize("coord", ["h", "s"])
def test_temperature_inverse_scalar_and_array_roundtrip(dataset: str, coord: str) -> None:
    mix = Mixture(0.5, dataset=dataset)
    lo, hi = mix.valid_range
    temps = np.linspace(lo + 0.5, hi - 0.5, 120)
    grid = mix.properties(temps)
    prop_row = PROPERTY_NAMES.index(coord)
    values = grid[prop_row]
    solved = mix.temperature(**{coord: values})
    assert solved.shape == values.shape
    assert np.max(np.abs(solved - temps)) <= 1e-9
    # Newton 终点坐标残差（以温度等效）
    back = mix.property(coord, solved)
    cp = mix.property("cp", solved)
    assert np.max(np.abs(back - values) / cp) <= 1e-11
    # 标量路径
    for target in (temps[0], temps[37], temps[-1]):
        st = mix.state(T=float(target))
        raw = getattr(st, coord)
        solved_scalar = mix.temperature(**{coord: raw})
        assert isinstance(solved_scalar, float)
        assert solved_scalar == pytest.approx(float(target), abs=1e-9)
    # 端点精确反解
    for edge in (lo, hi):
        st = mix.state(T=float(edge))
        solved_edge = mix.temperature(**{coord: getattr(st, coord)})
        assert solved_edge == pytest.approx(edge, abs=1e-9)


def test_temperature_inverse_shapes_empty_and_errors() -> None:
    mix = Mixture(0.5)
    lo, hi = mix.valid_range
    temps = np.linspace(lo + 1.0, hi - 1.0, 6).reshape(2, 3)
    h_values = mix.property("h", temps)
    solved = mix.temperature(h=h_values)
    assert solved.shape == temps.shape
    assert np.allclose(solved, temps, atol=1e-9)
    assert mix.temperature(h=np.array([])).shape == (0,)
    with pytest.raises(InvalidInputError):
        mix.temperature()
    with pytest.raises(InvalidInputError):
        mix.temperature(h=0.0, s=0.0)
    with pytest.raises(PropertyOutOfRangeError):
        mix.temperature(h=1e12)
    with pytest.raises(PropertyOutOfRangeError):
        mix.temperature(s=np.array([1e12]))
    with pytest.raises(InvalidInputError):
        mix.temperature(h="bad")
    with pytest.raises(InvalidInputError):
        mix.temperature(h=np.array([float("nan")]))


def test_kelvin_state_h_inverse_returns_kelvin() -> None:
    mix = Mixture(0.5, temperature_unit="K")
    state = mix.state(T=298.15)
    solved = mix.temperature(h=state.h)
    assert solved == pytest.approx(298.15, abs=1e-9)
    h_range = mix.property("h", np.array(mix.valid_range))
    solved_arr = mix.temperature(h=h_range)
    assert solved_arr == pytest.approx(np.array(mix.valid_range), abs=1e-9)


def test_dataset_contract_validation_rejects_mismatch() -> None:
    class FakeModule:
        pass

    real = get_dataset("tp5").module
    fake = FakeModule()
    for attr in dir(real):
        if attr.startswith("__"):
            continue
        setattr(fake, attr, getattr(real, attr))
    fake.DATASET_ID = "egw.sr1"
    with pytest.raises(egasp.RuntimeDataError):
        Dataset("tp5", fake)

    fake2 = FakeModule()
    for attr in dir(real):
        if attr.startswith("__"):
            continue
        setattr(fake2, attr, getattr(real, attr))
    fake2.MODEL_VERSION = "9.9.9"
    with pytest.raises(egasp.RuntimeDataError):
        Dataset("tp5", fake2)

    fake3 = FakeModule()
    for attr in dir(real):
        if attr.startswith("__"):
            continue
        setattr(fake3, attr, getattr(real, attr))
    fake3.CONVERSION = None
    with pytest.raises(egasp.RuntimeDataError):
        Dataset("tp5", fake3)

    fake4 = FakeModule()
    for attr in dir(real):
        if attr.startswith("__"):
            continue
        setattr(fake4, attr, getattr(real, attr))
    fake4._DIGEST = "0" * 64
    with pytest.raises(egasp.RuntimeDataError):
        Dataset("tp5", fake4)
    clear_dataset_cache()
    assert get_dataset("tp5") is not get_dataset("sr1")


def test_reference_temperature_type_is_validated_once_in_model() -> None:
    real = get_dataset("tp5").module
    metadata = decode_module(real)
    metadata["h_reference_c"] = "25"
    with pytest.raises(egasp.RuntimeDataError, match="h_reference_c"):
        Model(metadata, dataset_id="egw.tp5", version=real.MODEL_VERSION, conversion=dict(real.CONVERSION))


def test_dataset_still_enforces_reference_temperature_tolerance(monkeypatch: pytest.MonkeyPatch) -> None:
    real = get_dataset("tp5").module
    metadata = decode_module(real)
    metadata["s_reference_c"] = 30.0
    monkeypatch.setattr("egasp._datasets.decode_module", lambda module: metadata)
    with pytest.raises(egasp.RuntimeDataError, match="原定参考温度"):
        Dataset("tp5", real)


def test_temperature_validation_paths_agree_between_scalar_and_array() -> None:
    mix = Mixture(0.5)
    expected = float(mix.properties(25.0)[0])
    assert mix.property("rho", 25.0) == pytest.approx(expected, rel=1e-15)
    assert mix.property("rho", 25) == pytest.approx(expected, rel=1e-15)
    assert mix.property("rho", np.float64(25.0)) == pytest.approx(expected, rel=1e-15)
    assert float(mix.property("rho", np.array(25.0))) == pytest.approx(expected, rel=1e-15)
    assert np.allclose(mix.property("rho", np.array([25.0])), [expected], rtol=1e-15)
    for bad in (True, "25", float("nan")):
        with pytest.raises(InvalidInputError):
            mix.property("rho", bad)
        with pytest.raises(InvalidInputError):
            mix.phase_status(bad)
        with pytest.raises(InvalidInputError):
            mix.in_valid_range(bad)
    for bad_temp in (mix.valid_range[1] + 1.0, mix.valid_range[0] - 1.0):
        with pytest.raises(PropertyOutOfRangeError) as scalar_error:
            mix.property("rho", bad_temp)
        with pytest.raises(PropertyOutOfRangeError) as array_error:
            mix.property("rho", np.array([bad_temp]))
        assert str(scalar_error.value) == str(array_error.value)
    # 0 维数组与标量走同一判定
    assert mix.phase_status(np.array(25.0)) is mix.phase_status(25.0)
    assert mix.in_valid_range(np.array(25.0)) is mix.in_valid_range(25.0)
    assert mix.phase_status(np.array([mix.model_temperature_range[1] + 1.0]))[0] is PhaseStatus.OUTSIDE_DOMAIN
