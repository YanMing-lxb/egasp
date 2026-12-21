"""表格原生桥接的标量查询入口（固定 TP5；SR-1 仅 Python 库 API 提供）。

编号、状态码与物性元数据统一来自 ``egasp._abi_contract``。
状态码与表格错误映射：
1 SUCCESS -> 数值；2 INVALID_ARGUMENT -> #VALUE!；3 OUT_OF_RANGE -> #NUM!；
4 NOT_AVAILABLE（相态无效或覆盖外无数据） -> #N/A；5 INTERNAL_ERROR -> #VALUE!。
"""

from __future__ import annotations

from functools import lru_cache
from math import isfinite
from operator import attrgetter

from egasp._abi_contract import (
    ABI_VERSION,
    ABI_VERSION_CODE,
    PROPERTY_BY_ID,
    BasisCode,
    BridgeStatus,
    PropertyKind,
    TemperatureUnitCode,
)
from egasp._properties import PhaseStatus
from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError
from egasp.mixture import Mixture

# 非热物性 source 的显式读取表；新增 source 必须同步登记，否则契约测试立即失败。
_SOURCE_GETTERS = {
    "freezing_point": attrgetter("freezing_point"),
    "boiling_point": attrgetter("boiling_point"),
    "volume_fraction": attrgetter("volume_fraction"),
    "mass_fraction": attrgetter("mass_fraction"),
}

__all__ = [
    "ABI_VERSION",
    "ABI_VERSION_CODE",
    "BridgeStatus",
    "evaluate_property",
]


@lru_cache(maxsize=256)
def _mixture(basis: int, fraction: float, unit: int) -> Mixture:
    return Mixture(
        fraction,
        fraction_type="volume" if basis == BasisCode.VOLUME_FRACTION else "mass",
        dataset="tp5",
        temperature_unit="K" if unit == TemperatureUnitCode.KELVIN else "C",
    )


def evaluate_property(
    prop: int,
    basis: int,
    fraction: float,
    temperature: float,
    unit: int,
) -> tuple[BridgeStatus, float | None]:
    """验证表格 ABI 输入并复用 ``Mixture`` 标量内核。

    热物性（1–6）校验温度并参与计算；相界与浓度换算（7–10）忽略温度，
    但非有限温度仍按非法参数拒绝。
    """
    spec = PROPERTY_BY_ID.get(prop)
    if spec is None:
        return BridgeStatus.INVALID_ARGUMENT, None
    if (
        basis not in (BasisCode.VOLUME_FRACTION, BasisCode.MASS_FRACTION)
        or unit not in (TemperatureUnitCode.CELSIUS, TemperatureUnitCode.KELVIN)
        or not isfinite(fraction)
        or not isfinite(temperature)
    ):
        return BridgeStatus.INVALID_ARGUMENT, None

    try:
        mix = _mixture(basis, fraction, unit)
        if spec.kind is PropertyKind.THERMAL:
            phase = mix.phase_status(temperature)
            if phase is PhaseStatus.OUTSIDE_DOMAIN:
                return BridgeStatus.OUT_OF_RANGE, None
            if phase is not PhaseStatus.SINGLE_PHASE:
                return BridgeStatus.NOT_AVAILABLE, None
            value = float(mix.property(spec.code, temperature))
        else:
            reader = _SOURCE_GETTERS.get(spec.source)
            if reader is None:
                return BridgeStatus.INTERNAL_ERROR, None
            raw = reader(mix)
            if raw is None:
                return BridgeStatus.NOT_AVAILABLE, None
            value = float(raw)
        return (BridgeStatus.SUCCESS, value) if isfinite(value) else (BridgeStatus.NOT_AVAILABLE, None)
    except InvalidInputError:
        return BridgeStatus.INVALID_ARGUMENT, None
    except PropertyOutOfRangeError:
        return BridgeStatus.OUT_OF_RANGE, None
    except Exception:
        # 其余库内异常（如数据包损坏）与未预期异常统一收口为内部错误，避免穿透 ABI。
        return BridgeStatus.INTERNAL_ERROR, None
