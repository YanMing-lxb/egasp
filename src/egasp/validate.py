"""输入规范化与校验 — 纯函数，不依赖 numpy / 内嵌模型。"""

from __future__ import annotations

import math
from numbers import Real
from typing import Any, Final

from egasp._properties import KELVIN_OFFSET, PROPERTY_INDEX
from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError

CONC_MIN: Final[float] = 0.0
CONC_MAX: Final[float] = 1.0
FRACTION_EPS: Final[float] = 1e-12

_FRACTION_TYPES: Final[dict[str, str]] = {
    "volume": "volume",
    "mass": "mass",
}
_TEMPERATURE_UNIT_MAP: Final[dict[str, str]] = {
    "c": "C",
    "celsius": "C",
    "k": "K",
    "kelvin": "K",
}


def normalize_fraction_type(fraction_type: str) -> str:
    """把浓度口径规范化为 ``volume`` / ``mass``；非法值抛 ``InvalidInputError``。"""
    if not isinstance(fraction_type, str):
        raise InvalidInputError(
            f"无效浓度类型 {fraction_type!r}，支持的值: volume/mass",
            value=fraction_type,
        )
    key = fraction_type.strip().lower()
    if key not in _FRACTION_TYPES:
        raise InvalidInputError(
            f"无效浓度类型 {fraction_type!r}，支持的值: volume/mass",
            value=fraction_type,
        )
    return _FRACTION_TYPES[key]


def normalize_property_name(name: str) -> str:
    """校验物性名必须是六物性之一；不接受旧别名。"""
    if not isinstance(name, str):
        raise InvalidInputError(
            f"无效物性名 {name!r}，可选值: {'/'.join(PROPERTY_INDEX)}",
            value=name,
        )
    key = name.strip().lower()
    if key not in PROPERTY_INDEX:
        raise InvalidInputError(
            f"无效物性名 {name!r}，可选值: {'/'.join(PROPERTY_INDEX)}",
            value=name,
        )
    return key


def normalize_temperature_unit(temperature_unit: str) -> str:
    """把温度单位规范化为 ``C`` / ``K``；非法单位抛 ``InvalidInputError``。"""
    if not isinstance(temperature_unit, str):
        raise InvalidInputError(f"无效温度单位 {temperature_unit!r}，支持的值: C/K", value=temperature_unit)
    key = temperature_unit.strip().lower()
    if key not in _TEMPERATURE_UNIT_MAP:
        raise InvalidInputError(f"无效温度单位 {temperature_unit!r}，支持的值: C/K", value=temperature_unit)
    return _TEMPERATURE_UNIT_MAP[key]


def require_scalar_real(value: object, *, param: str = "value") -> float:
    """要求输入为标量实数（int/float/numpy 标量），返回 float；bool/数组/字符串拒绝。"""
    if not is_scalar_real(value):
        raise InvalidInputError(
            f"{param}必须是标量实数，得到 {value!r}；数组/批量查询请使用 Mixture.properties()/temperature()",
            value=value,
        )
    try:
        return float(value)
    except OverflowError as exc:
        raise InvalidInputError(f"{param}超出浮点数可表示范围，得到 {value!r}", value=value) from exc


def check_finite(value: float, *, param: str = "value") -> float:
    """检查 value 为有限数值；NaN / ±Inf 抛 ``InvalidInputError``。"""
    if not math.isfinite(value):
        raise InvalidInputError(f"{param} 必须是有限数值，得到 {value!r}", value=value)
    return value


def clamp_or_raise(value: float, lo: float, hi: float, *, param: str = "value") -> float:
    """检查有限性且``value ∈ [lo, hi]``；超范围抛 ``PropertyOutOfRangeError``。"""
    check_finite(value, param=param)
    if value < lo or value > hi:
        raise PropertyOutOfRangeError(value, lo, hi, param=param)
    return value


def validate_concentration(value: float) -> float:
    """校验浓度分数 ∈ [0, 1]；超范围抛 ``PropertyOutOfRangeError``。"""
    return clamp_or_raise(value, CONC_MIN, CONC_MAX, param="浓度")


def temperature_offset(unit: str) -> float:
    """返回已规范化温度单位的摄氏偏移量（单位须先经 ``normalize_temperature_unit``）。"""
    return KELVIN_OFFSET if unit == "K" else 0.0


def is_scalar_real(value: Any) -> bool:
    """普通实数（int/float/numpy 标量）算标量；bool 与数组不算。"""
    return isinstance(value, Real) and not isinstance(value, bool)


__all__ = [
    "CONC_MAX",
    "CONC_MIN",
    "FRACTION_EPS",
    "check_finite",
    "clamp_or_raise",
    "is_scalar_real",
    "normalize_fraction_type",
    "normalize_property_name",
    "normalize_temperature_unit",
    "require_scalar_real",
    "temperature_offset",
    "validate_concentration",
]
