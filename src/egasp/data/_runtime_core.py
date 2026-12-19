"""运行时表共享纯函数内核（供 RuntimeAdapter 使用）。

只放无状态纯函数：越界 / 非有限输入的异常约定由调用方决定，
不在此处抛出库级异常；不依赖 numpy（标量路径可脱离 numpy 运行）。
"""

from __future__ import annotations

from typing import Any


def mass_fraction(phi: Any, rho_w: float, rho_eg: float) -> Any:
    """体积分数（0–1）→ 质量分数（0–1），按 20 °C 端点密度换算。"""
    return phi * rho_eg / (phi * rho_eg + (1.0 - phi) * rho_w)


def volume_fraction(mass: Any, rho_w: float, rho_eg: float) -> Any:
    """质量分数（0–1）→ 体积分数（0–100 vol%），按 20 °C 端点密度换算。"""
    return 100.0 * mass * rho_w / (rho_eg * (1.0 - mass) + mass * rho_w)
