"""输入规范化：查询类型与物性 key 对空白/大小写宽容。"""

from __future__ import annotations

import pytest

from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError
from egasp.validate import (
    normalize_query_type,
    normalize_temp_unit,
    validate_concentration,
    validate_prop_key,
)


@pytest.mark.parametrize("raw", ["volume", " V ", "Volume", "V"])
def test_normalize_query_type_volume(raw: str) -> None:
    assert normalize_query_type(raw) == "volume"


@pytest.mark.parametrize("raw", ["mass", " M ", "Mass", "M"])
def test_normalize_query_type_mass(raw: str) -> None:
    assert normalize_query_type(raw) == "mass"


def test_normalize_query_type_empty_uses_default() -> None:
    assert normalize_query_type("   ") == "volume"
    assert normalize_query_type("", "mass") == "mass"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (" RHO ", "rho"),
        ("Rho", "rho"),
        ("rho", "rho"),
        ("density", "rho"),
        ("specific_heat", "cp"),
        ("enthalpy", "h"),
        ("thermal_conductivity", "k"),
        ("viscosity", "mu"),
        ("s", "s"),
        ("ENTROPY", "s"),
    ],
)
def test_validate_prop_key_normalizes(raw: str, expected: str) -> None:
    assert validate_prop_key(raw) == expected


def test_invalid_keys_raise() -> None:
    with pytest.raises(InvalidInputError):
        normalize_query_type("concentration")
    with pytest.raises(InvalidInputError):
        validate_prop_key("pressure")


def test_validate_concentration_accepts_bounds() -> None:
    assert validate_concentration(0.0) == 0.0
    assert validate_concentration(1.0) == 1.0
    assert validate_concentration(0.5) == 0.5


@pytest.mark.parametrize("value", [-0.01, 1.01])
def test_validate_concentration_out_of_range(value: float) -> None:
    with pytest.raises(PropertyOutOfRangeError):
        validate_concentration(value)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_validate_concentration_non_finite(value: float) -> None:
    with pytest.raises(InvalidInputError):
        validate_concentration(value)


@pytest.mark.parametrize("bad", [None, 273, ["K"], b"K", True])
def test_normalize_temp_unit_rejects_non_string(bad: object) -> None:
    """非字符串温度单位必须统一抛 InvalidInputError，而不是 AttributeError。"""
    with pytest.raises(InvalidInputError):
        normalize_temp_unit(bad)  # type: ignore[arg-type]


def test_normalize_temp_unit_accepts_aliases() -> None:
    assert normalize_temp_unit(" c ") == "C"
    assert normalize_temp_unit("Kelvin") == "K"
