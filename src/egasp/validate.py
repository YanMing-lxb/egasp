"""输入规范化与校验 — 纯函数，零 logger 依赖。"""

from __future__ import annotations

import math
from typing import Final

from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError

# ---------------------------------------------------------------------------
# 有效域常量（CLI / 内核 / Excel 层共用，避免多处硬编码）
# ---------------------------------------------------------------------------

# TP5 物性表覆盖的浓度与温度范围
CONC_MIN: Final[float] = 0.0
CONC_MAX: Final[float] = 1.0
# 相界锚点覆盖的浓度范围
FB_CONC_MIN: Final[float] = 0.0
FB_CONC_MAX: Final[float] = 1.0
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
    "cp": "cp",
    "h": "h",
    "k": "k",
    "mu": "mu",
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
        raise InvalidInputError(f"无效物性参数 '{key}'，可选值: rho/cp/h/k/mu")
    return _PROP_KEY_MAP[raw]


def normalize_temp_unit(temp_unit: str) -> str:
    """将温度单位规范化为 'C'（摄氏度）/ 'K'（开尔文）。

    非法单位 raise InvalidInputError。大小写不敏感。
    """
    key = temp_unit.strip().lower()
    if key not in _TEMP_UNIT_MAP:
        raise InvalidInputError(f"无效温度单位 '{temp_unit}'，支持的值: C/celsius/K/kelvin")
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


def validate_fb_concentration(value: float) -> float:
    """校验浓度 ∈ [0, 1]（小数分数），超范围 raise PropertyOutOfRangeError。"""
    return clamp_or_raise(value, FB_CONC_MIN, FB_CONC_MAX, param="浓度")


def validate_temperature(value: float) -> float:
    """校验温度 ∈ [-50, 125] °C，超范围 raise PropertyOutOfRangeError。"""
    return clamp_or_raise(value, TEMP_MIN, TEMP_MAX, param="温度")
