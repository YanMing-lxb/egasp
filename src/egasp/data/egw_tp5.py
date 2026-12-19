"""EGW-TP5 0.1.16 运行时适配层（内嵌系数模型，按名取物性）。"""

from __future__ import annotations

from egasp.data import _egw_tp5
from egasp.data.runtime_adapter import RuntimeAdapter


class TP5Runtime(RuntimeAdapter):
    """EGW-TP5 连续系数模型适配层（0–100 vol%，-50–125 °C）。"""

    _MODEL_MODULE = _egw_tp5
    _LABEL = "EGW-TP5 0.1.16"
    _DEFAULT_COMPOSITION = (998.4004207139702, 1113.5904476903281)


__all__ = ["TP5Runtime"]
