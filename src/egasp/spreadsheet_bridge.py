"""表格原生桥接的标量查询入口（固定 TP5；SR-1 仅 Python 库 API 提供）。

状态码与表格错误映射：
1 SUCCESS -> 数值；2 INVALID_ARGUMENT -> #VALUE!；3 OUT_OF_RANGE -> #NUM!；
4 NOT_AVAILABLE（相态无效或覆盖外无数据） -> #N/A；5 INTERNAL_ERROR -> #VALUE!。
"""

from __future__ import annotations

from functools import lru_cache
from math import isfinite

from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError
from egasp.mixture import Mixture

ABI_VERSION = 3
SUCCESS = 1
INVALID_ARGUMENT = 2
OUT_OF_RANGE = 3
NOT_AVAILABLE = 4
INTERNAL_ERROR = 5
_THERMAL_BY_ID = {1: "rho", 2: "cp", 3: "h", 4: "k", 5: "mu", 10: "s"}
_PHASE_BY_ID = {6: 0, 7: 1}
_FRACTION_BY_ID = {8: 0, 9: 1}


@lru_cache(maxsize=256)
def _mixture(basis: int, fraction: float, unit: int) -> Mixture:
    return Mixture(
        fraction,
        fraction_type="volume" if basis == 1 else "mass",
        dataset="tp5",
        temp_unit="K" if unit == 2 else "C",
    )


def evaluate_property(
    prop: int,
    basis: int,
    fraction: float,
    temperature: float,
    unit: int,
) -> tuple[int, float | None]:
    """验证表格 ABI 输入并复用 ``Mixture`` 标量内核。

    温度仅对热物性（1–5、10）校验和生效；相界与浓度换算（6–9）忽略温度，
    但非有限温度仍按非法参数拒绝。
    """
    if prop not in _THERMAL_BY_ID and not 6 <= prop <= 9:
        return INVALID_ARGUMENT, None
    if basis not in (1, 2) or unit not in (1, 2) or not isfinite(fraction) or not isfinite(temperature):
        return INVALID_ARGUMENT, None

    try:
        mix = _mixture(basis, fraction, unit)
        if prop in _PHASE_BY_ID:
            value = mix.phase_limits[_PHASE_BY_ID[prop]]
            if value is None or not isfinite(value):
                return NOT_AVAILABLE, None
            return SUCCESS, float(value)
        if prop in _FRACTION_BY_ID:
            value = mix.mass_fraction if _FRACTION_BY_ID[prop] == 0 else mix.volume_fraction
            return (SUCCESS, float(value)) if isfinite(value) else (NOT_AVAILABLE, None)

        phase = mix.phase(temperature)
        if phase == "outside_domain":
            return OUT_OF_RANGE, None
        if phase != "single_phase":
            return NOT_AVAILABLE, None
        value = float(mix.prop(_THERMAL_BY_ID[prop], temperature))
        return (SUCCESS, value) if isfinite(value) else (NOT_AVAILABLE, None)
    except InvalidInputError:
        return INVALID_ARGUMENT, None
    except PropertyOutOfRangeError:
        return OUT_OF_RANGE, None
    except Exception:
        # 其余库内异常（如数据包损坏）与未预期异常统一收口为内部错误，避免穿透 ABI。
        return INTERNAL_ERROR, None
