"""构建自检与探针共用的参考工况与金值（25 °C、乙二醇体积分数 0.5）。"""

from __future__ import annotations

from typing import Final

from egasp._properties import KELVIN_OFFSET, REFERENCE_TEMPERATURE_C

REFERENCE_VOLUME_FRACTION: Final[float] = 0.5
REFERENCE_TEMPERATURE_K: Final[float] = REFERENCE_TEMPERATURE_C + KELVIN_OFFSET
REFERENCE_MASS_FRACTION: Final[float] = 0.5272704841435676
REFERENCE_FREEZING_C: Final[float] = -37.491
REFERENCE_BOILING_K: Final[float] = 380.786

# 六项热物性在参考工况下的标量结果，键为 ABI 物性代码。
GOLDEN_VALUES: Final[dict[str, float]] = {
    "rho": 1064.7333959645473,
    "cp": 3368.830673953861,
    "k": 0.3846166045226447,
    "mu": 0.003454459223723811,
    "h": -187512.95765073202,
    "s": -289.31945874135585,
}

# 探针头文件中额外需要的浓度换算金值。
GOLDEN_PROBE_VALUES: Final[dict[str, float]] = {
    **GOLDEN_VALUES,
    "mass_fraction": REFERENCE_MASS_FRACTION,
}

__all__ = [
    "GOLDEN_PROBE_VALUES",
    "GOLDEN_VALUES",
    "REFERENCE_BOILING_K",
    "REFERENCE_FREEZING_C",
    "REFERENCE_MASS_FRACTION",
    "REFERENCE_TEMPERATURE_C",
    "REFERENCE_TEMPERATURE_K",
    "REFERENCE_VOLUME_FRACTION",
]
