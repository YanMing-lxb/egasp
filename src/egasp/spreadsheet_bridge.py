"""表格原生桥接的标量查询入口。"""

from math import isfinite

from egasp import fb_props
from egasp.compiled import compile_tp5_mixture
from egasp.exceptions import EGASPError, InvalidInputError, PropertyOutOfRangeError
from egasp.validate import TEMP_MAX, TEMP_MIN, clamp_or_raise, validate_concentration

ABI_VERSION = 3
SUCCESS = 1
INVALID_ARGUMENT = 2
OUT_OF_RANGE = 3
NOT_AVAILABLE = 4
INTERNAL_ERROR = 5
THERMAL_PROPERTIES = ("rho", "cp", "h", "k", "mu", "s")
_THERMAL_BY_ID = {1: "rho", 2: "cp", 3: "h", 4: "k", 5: "mu", 10: "s"}


def evaluate_property(
    prop: int,
    basis: int,
    fraction: float,
    temperature: float,
    unit: int,
) -> tuple[int, float | None]:
    """验证表格 ABI 输入并复用 Python 标量内核。"""
    if prop not in _THERMAL_BY_ID and not 6 <= prop <= 9:
        return INVALID_ARGUMENT, None
    if basis not in (1, 2) or unit not in (1, 2) or not isfinite(fraction):
        return INVALID_ARGUMENT, None

    try:
        offset = 273.15 if unit == 2 else 0.0
        clamp_or_raise(temperature, TEMP_MIN + offset, TEMP_MAX + offset, param="温度")
        query_type = "volume" if basis == 1 else "mass"
        if 6 <= prop <= 9:
            # 冰沸点 / 质量↔体积换算全部来自 TP5
            mass, volume, freezing, boiling = fb_props(fraction, query_type)
            value = (freezing, boiling, mass, volume)[prop - 6]
            if value is None:
                return OUT_OF_RANGE, None
            result = value + offset if prop < 8 else value
            return (SUCCESS, result) if isfinite(result) else (NOT_AVAILABLE, None)
        if basis == 2:
            _, volume, _, _ = fb_props(fraction, query_type)
            fraction = volume
        validate_concentration(fraction)
        mixture = compile_tp5_mixture(fraction * 100.0)
        values = dict(zip(mixture.property_names, mixture.evaluate(temperature - offset), strict=False))
        value = float(values[_THERMAL_BY_ID[prop]])
        return (SUCCESS, value) if isfinite(value) else (NOT_AVAILABLE, None)
    except InvalidInputError:
        return INVALID_ARGUMENT, None
    except PropertyOutOfRangeError:
        return OUT_OF_RANGE, None
    except EGASPError:
        # 其余库内异常（如数据包损坏）统一收口为内部错误，避免穿透 ABI。
        return INTERNAL_ERROR, None
    except Exception:
        # 未预期异常兜底：表格端拿到稳定的内部错误码，而非崩溃。
        return INTERNAL_ERROR, None
