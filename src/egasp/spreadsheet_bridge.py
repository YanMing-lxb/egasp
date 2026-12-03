"""表格原生桥接的标量查询入口。"""

from math import isfinite

from egasp import compile_mixture, fb_props
from egasp.exceptions import InvalidInputError, MissingPropertyDataError, PropertyOutOfRangeError
from egasp.validate import validate_concentration, validate_temperature

ABI_VERSION = 1
SUCCESS = 1
INVALID_ARGUMENT = 2
OUT_OF_RANGE = 3
MISSING_DATA = 4
INTERNAL_ERROR = 5
THERMAL_PROPERTIES = ("rho", "cp", "h", "k", "mu")


def evaluate_property(prop: int, concentration_type: int, fraction: float, temp_c: float) -> tuple[int, float | None]:
    """验证表格 ABI 输入并复用 Python 标量内核。"""
    if not 1 <= prop <= 9 or concentration_type not in (1, 2) or not isfinite(fraction) or not isfinite(temp_c):
        return INVALID_ARGUMENT, None

    try:
        validate_temperature(temp_c)
        if prop >= 6:
            # 冰沸点 / 质量↔体积换算走 fb 域（0.00–0.95），不按五物性体积域判界
            mass, volume, freezing, boiling = fb_props(fraction, "volume" if concentration_type == 1 else "mass")
            value = (freezing, boiling, mass, volume)[prop - 6]
            if value is None:
                return MISSING_DATA, None
            return SUCCESS, value * 100 if prop >= 8 else value
        if concentration_type == 2:
            # 质量输入先换算体积，再按五物性体积域 0.1–0.9 判界
            _, volume, _, _ = fb_props(fraction, "mass")
            if volume is None:
                return MISSING_DATA, None
            validate_concentration(volume)
            fraction = volume
        else:
            validate_concentration(fraction)
        mixture = compile_mixture(fraction)
        return SUCCESS, float(getattr(mixture, THERMAL_PROPERTIES[prop - 1])(round(temp_c, 6)))
    except InvalidInputError:
        return INVALID_ARGUMENT, None
    except PropertyOutOfRangeError:
        return OUT_OF_RANGE, None
    except MissingPropertyDataError:
        return MISSING_DATA, None
