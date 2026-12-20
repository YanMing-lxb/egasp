"""egasp 公开常量与布局契约的唯一来源。

``PROPERTY_NAMES`` 是六物性数组/状态的行序 ABI；内嵌数据模块解码时会与此处
常量严格比对，不一致直接抛 ``RuntimeDataError``，避免静默错位。
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

PROPERTY_NAMES: Final[tuple[str, ...]] = ("rho", "cp", "h", "k", "mu", "s")
PROPERTY_INDEX: Final[MappingProxyType[str, int]] = MappingProxyType(
    {name: index for index, name in enumerate(PROPERTY_NAMES)}
)
PROPERTY_UNITS: Final[MappingProxyType[str, str]] = MappingProxyType(
    {
        "rho": "kg/m3",
        "cp": "J/(kg*K)",
        "h": "J/kg",
        "k": "W/(m*K)",
        "mu": "Pa*s",
        "s": "J/(kg*K)",
    }
)
RHO: Final[int] = 0
CP: Final[int] = 1
H: Final[int] = 2
K: Final[int] = 3
MU: Final[int] = 4
S: Final[int] = 5

DERIVED_NAMES: Final[tuple[str, ...]] = ("nu", "alpha", "pr")
KELVIN_OFFSET: Final[float] = 273.15
REFERENCE_TEMPERATURE_C: Final[float] = 25.0
DOMAIN_TOL: Final[float] = 1e-9
