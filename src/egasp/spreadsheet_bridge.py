"""表格原生桥接的标量查询入口。"""

from math import isfinite

from egasp import compile_mixture, fb_props
from egasp.exceptions import InvalidInputError, MissingPropertyDataError, PropertyOutOfRangeError
from egasp.validate import TEMP_MAX, TEMP_MIN, clamp_or_raise, validate_concentration

ABI_VERSION = 2
SUCCESS = 1
INVALID_ARGUMENT = 2
OUT_OF_RANGE = 3
MISSING_DATA = 4
INTERNAL_ERROR = 5
THERMAL_PROPERTIES = ("rho", "cp", "h", "k", "mu")


def evaluate_property(
    prop: int, basis: int, fraction: float, temperature: float, unit: int,
) -> tuple[int, float | None]:
    """验证表格 ABI 输入并复用 Python 标量内核。"""
    if not 1 <= prop <= 9 or basis not in (1, 2) or unit not in (1, 2) or not isfinite(fraction):
        return INVALID_ARGUMENT, None

    try:
        offset = 273.15 if unit == 2 else 0.0
        clamp_or_raise(temperature, TEMP_MIN + offset, TEMP_MAX + offset, param="温度")
        query_type = "volume" if basis == 1 else "mass"
        if prop >= 6:
            # 冰沸点 / 质量↔体积换算走 fb 域（0.00–0.95），不按五物性体积域判界
            mass, volume, freezing, boiling = fb_props(fraction, query_type)
            value = (freezing, boiling, mass, volume)[prop - 6]
            if value is None:
                return MISSING_DATA, None
            return SUCCESS, value + offset if prop < 8 else value
        if basis == 2:
            # 质量输入先换算体积，再按五物性体积域 0.1–0.9 判界
            _, volume, _, _ = fb_props(fraction, query_type)
            if volume is None:
                return MISSING_DATA, None
            fraction = volume
        validate_concentration(fraction)
        mixture = compile_mixture(fraction)
        return SUCCESS, float(getattr(mixture, THERMAL_PROPERTIES[prop - 1])(round(temperature - offset, 6)))
    except InvalidInputError:
        return INVALID_ARGUMENT, None
    except PropertyOutOfRangeError:
        return OUT_OF_RANGE, None
    except MissingPropertyDataError:
        return MISSING_DATA, None
