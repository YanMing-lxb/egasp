"""运行时表共享纯函数内核（供 RuntimeAdapter 使用）。

只放无状态纯函数：越界 / 非有限输入的异常约定由调用方决定，
不在此处抛出库级异常。
"""

from __future__ import annotations

import numpy as np


def mass_fraction(phi: np.ndarray | float, rho_w: float, rho_eg: float) -> np.ndarray | float:
    """体积分数（0–1）→ 质量分数（0–1），按 20 °C 端点密度换算。"""
    return phi * rho_eg / (phi * rho_eg + (1.0 - phi) * rho_w)


def volume_fraction(mass: np.ndarray | float, rho_w: float, rho_eg: float) -> np.ndarray | float:
    """质量分数（0–1）→ 体积分数（0–100 vol%），按 20 °C 端点密度换算。"""
    return 100.0 * mass * rho_w / (rho_eg * (1.0 - mass) + mass * rho_w)
