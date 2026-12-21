"""公开枚举、物性行序与单位契约的兼容视图。

事实统一定义在 ``egasp._registry``；本模块只保留既有私有导入路径。
"""

from __future__ import annotations

from egasp._registry import (
    DOMAIN_TOL,
    KELVIN_OFFSET,
    PROPERTY_INDEX,
    PROPERTY_NAMES,
    PROPERTY_UNITS,
    REFERENCE_TEMPERATURE_C,
    PhaseStatus,
    Property,
)

__all__ = [
    "DOMAIN_TOL",
    "KELVIN_OFFSET",
    "PROPERTY_INDEX",
    "PROPERTY_NAMES",
    "PROPERTY_UNITS",
    "PhaseStatus",
    "Property",
    "REFERENCE_TEMPERATURE_C",
]
