"""EGW-SR1 0.1.5 运行时适配层（内嵌系数模型，按名取物性）。"""

from __future__ import annotations

from egasp.data import _egw_sr1
from egasp.data.runtime_adapter import RuntimeAdapter


class SR1Runtime(RuntimeAdapter):
    """EGW-SR1 连续系数模型适配层（10–90 vol% 覆盖，表外为 NaN）。"""

    _MODEL_MODULE = _egw_sr1
    _LABEL = "EGW-SR1 0.1.5"


__all__ = ["SR1Runtime"]
