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


def evaluate_density(concentration_type: int, fraction: float, temp_c: float) -> tuple[int, float | None]:
    """验证密度原型的 ABI 输入并复用 Python 标量内核。"""
    if concentration_type not in (1, 2) or not isfinite(fraction) or not isfinite(temp_c):
        return INVALID_ARGUMENT, None

    try:
        fraction = validate_concentration(fraction)
        validate_temperature(temp_c)
        if concentration_type == 2:
            _, volume, _, _ = fb_props(fraction, "mass")
            if volume is None:
                return MISSING_DATA, None
            fraction = volume
        return SUCCESS, float(compile_mixture(fraction).rho(round(temp_c, 6)))
    except InvalidInputError:
        return INVALID_ARGUMENT, None
    except PropertyOutOfRangeError:
        return OUT_OF_RANGE, None
    except MissingPropertyDataError:
        return MISSING_DATA, None
