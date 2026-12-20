"""输入规范化与校验 — 纯函数，零 logger 依赖。"""

from __future__ import annotations

import math
from numbers import Real
from typing import Any, Final

from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError

# ---------------------------------------------------------------------------
# 有效域常量（CLI / 内核 / Excel 层共用，避免多处硬编码）
# ---------------------------------------------------------------------------

# TP5 物性表覆盖的浓度与温度范围
CONC_MIN: Final[float] = 0.0
CONC_MAX: Final[float] = 1.0
KELVIN_OFFSET: Final[float] = 273.15
# 质量↔体积分数往返换算的浮点容差：端点附近 ulp 偏差在此范围内吸附回 [0,1]。
FRACTION_EPS: Final[float] = 1e-12
TEMP_MIN: Final[float] = -50.0
TEMP_MAX: Final[float] = 125.0

_VALID_TYPES: Final[dict[str, str]] = {
    "volume": "volume",
    "v": "volume",
    "mass": "mass",
    "m": "mass",
}

_PROP_KEY_MAP: Final[dict[str, str]] = {
    "rho": "rho",
    "density": "rho",
    "cp": "cp",
    "specific_heat": "cp",
    "h": "h",
    "enthalpy": "h",
    "k": "k",
    "thermal_conductivity": "k",
    "mu": "mu",
    "viscosity": "mu",
    "s": "s",
    "entropy": "s",
}

_TEMP_UNIT_MAP: Final[dict[str, str]] = {
    "c": "C",
    "celsius": "C",
    "k": "K",
    "kelvin": "K",
}


def normalize_query_type(query_type: str, default: str = "volume") -> str:
    """将 CLI/用户输入的查询类型规范化为 'volume' / 'mass'。

    空字符串或合法别名返回规范化值；非法值 raise InvalidInputError。
    """
    raw = str(query_type).strip()
    if raw == "":
        return default
    key = raw.lower()
    if key not in _VALID_TYPES:
        raise InvalidInputError(f"无效查询类型 '{query_type}'，支持的值: volume/v/mass/m")
    return _VALID_TYPES[key]


def validate_prop_key(key: str) -> str:
    """规范化物性 key；非法值 raise InvalidInputError。"""
    raw = str(key).strip().lower()
    if raw not in _PROP_KEY_MAP:
        raise InvalidInputError(
            f"无效物性参数 '{key}'，可选值: rho/cp/h/k/mu/s（别名 entropy/density/specific_heat/enthalpy/"
            "thermal_conductivity/viscosity）",
            value=key,
        )
    return _PROP_KEY_MAP[raw]


def require_scalar_real(value: object, *, param: str = "value") -> float:
    """要求输入为标量实数（int/float/numpy 标量），返回 float。

    数组、布尔、字符串与 None 一律抛 InvalidInputError；需要数组温度的入口
    应使用 ``prop()`` 或 ``CompiledMixture.evaluate()``。
    """
    if not is_scalar_real(value):
        raise InvalidInputError(
            f"{param}必须是标量实数，得到 {value!r}；数组/批量查询请使用 prop() 或 CompiledMixture.evaluate()",
            value=value,
        )
    try:
        return float(value)
    except OverflowError as exc:
        raise InvalidInputError(f"{param}超出浮点数可表示范围，得到 {value!r}", value=value) from exc


def normalize_temp_unit(temp_unit: str) -> str:
    """将温度单位规范化为 'C'（摄氏度）/ 'K'（开尔文）。

    非法单位或非字符串（如 None/数字）raise InvalidInputError。大小写不敏感。
    """
    if not isinstance(temp_unit, str):
        raise InvalidInputError(
            f"无效温度单位 '{temp_unit}'，支持的值: C/celsius/K/kelvin",
            value=temp_unit,
        )
    key = temp_unit.strip().lower()
    if key not in _TEMP_UNIT_MAP:
        raise InvalidInputError(f"无效温度单位 '{temp_unit}'，支持的值: C/celsius/K/kelvin", value=temp_unit)
    return _TEMP_UNIT_MAP[key]


def check_finite(value: float, *, param: str = "value") -> float:
    """检查 value 为有限数值；NaN / ±Inf 抛 InvalidInputError。"""
    if not math.isfinite(value):
        raise InvalidInputError(f"{param} 必须是有限数值，得到 {value!r}")
    return value


def clamp_or_raise(value: float, lo: float, hi: float, *, param: str = "value") -> float:
    """检查有限性且 value ∈ [lo, hi]；非有限抛 InvalidInputError，超范围抛 PropertyOutOfRangeError。"""
    check_finite(value, param=param)
    if value < lo or value > hi:
        raise PropertyOutOfRangeError(value, lo, hi, param=param)
    return value


def validate_concentration(value: float) -> float:
    """校验体积浓度 ∈ [0, 1]（小数分数），超范围 raise PropertyOutOfRangeError。"""
    return clamp_or_raise(value, CONC_MIN, CONC_MAX, param="浓度")


def validate_temperature(value: float) -> float:
    """校验温度 ∈ [-50, 125] °C，超范围 raise PropertyOutOfRangeError。"""
    return clamp_or_raise(value, TEMP_MIN, TEMP_MAX, param="温度")


def temperature_offset(unit: str) -> float:
    """返回已规范化温度单位的摄氏偏移量（单位须先经 normalize_temp_unit）。"""
    return KELVIN_OFFSET if unit == "K" else 0.0


def is_scalar_real(value: object) -> bool:
    """普通实数（int/float/numpy 标量）算标量；bool 与数组不算。"""
    return isinstance(value, Real) and not isinstance(value, bool)


def validate_temperature_array(values: Any) -> Any:
    """校验数组温度有限且位于有效域内；原样返回入参（不依赖 numpy 导入）。"""
    if values.size:
        low = float(values.min())
        high = float(values.max())
        if not (math.isfinite(low) and math.isfinite(high)):
            raise InvalidInputError("温度必须是有限数值")
        if low < TEMP_MIN or high > TEMP_MAX:
            raise PropertyOutOfRangeError(low if low < TEMP_MIN else high, TEMP_MIN, TEMP_MAX, param="温度")
    return values
