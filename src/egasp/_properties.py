"""公开枚举、物性行序与单位契约的唯一来源。

六物性固定行序为 ``rho, cp, k, mu, h, s``；``Property`` 为物性名枚举，
``PROPERTY_NAMES`` / ``PROPERTY_INDEX`` / ``PROPERTY_UNITS`` 与其保持严格
一致。内嵌数据模块解码时按名称校验本契约，不使用位置猜测。
"""

from __future__ import annotations

from enum import StrEnum
from types import MappingProxyType
from typing import Final


class Property(StrEnum):
    """六种可查询物性；枚举声明顺序即数组/State/JSON 的规范顺序。"""

    RHO = "rho"
    CP = "cp"
    K = "k"
    MU = "mu"
    H = "h"
    S = "s"

    @property
    def row(self) -> int:
        """该物性在 ``PROPERTY_NAMES`` 中的规范行号。"""
        return PROPERTY_INDEX[self.value]


class PhaseStatus(StrEnum):
    """温度点相对于模型域与单相有效域的状态。"""

    SINGLE_PHASE = "single_phase"
    PHASE_INVALID = "phase_invalid"
    OUTSIDE_DOMAIN = "outside_domain"


PROPERTY_NAMES: Final[tuple[str, ...]] = tuple(member.value for member in Property)
PROPERTY_INDEX: Final[MappingProxyType[str, int]] = MappingProxyType(
    {name: index for index, name in enumerate(PROPERTY_NAMES)}
)
# 对外展示用规范单位（Unicode 上标与乘点），所有 CLI/JSON/表格输出直接引用。
PROPERTY_UNITS: Final[MappingProxyType[str, str]] = MappingProxyType(
    {
        "rho": "kg/m³",
        "cp": "J/(kg·K)",
        "k": "W/(m·K)",
        "mu": "Pa·s",
        "h": "J/kg",
        "s": "J/(kg·K)",
    }
)

DERIVED_NAMES: Final[tuple[str, ...]] = ("nu", "alpha", "pr")
KELVIN_OFFSET: Final[float] = 273.15
REFERENCE_TEMPERATURE_C: Final[float] = 25.0
DOMAIN_TOL: Final[float] = 1e-9

__all__ = [
    "DERIVED_NAMES",
    "DOMAIN_TOL",
    "KELVIN_OFFSET",
    "PROPERTY_INDEX",
    "PROPERTY_NAMES",
    "PROPERTY_UNITS",
    "PhaseStatus",
    "Property",
    "REFERENCE_TEMPERATURE_C",
]
