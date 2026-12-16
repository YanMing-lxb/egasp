"""运行时表共享纯函数内核（供 RuntimeAdapter 使用）。

只放无状态纯函数：越界 / 非有限输入的异常或 NaN 约定由调用方决定，
不在此处抛出库级异常。
"""

from __future__ import annotations

from typing import Final

import numpy as np

# 浓度节点吸附容差（vol%）。
VOL_SNAP: Final = 1e-3


def vol_bracket(grid: np.ndarray, value: float, snap: float = VOL_SNAP) -> tuple[int, int, float]:
    """返回相邻浓度节点 ``(i0, i1, frac)``；命中节点时 ``i0 == i1`` 且权重为 0。

    调用方须先完成有限性与范围校验；本函数不判断越界。
    """
    i1 = int(np.searchsorted(grid, value, side="left"))
    i1 = min(max(i1, 1), len(grid) - 1)
    i0 = i1 - 1
    if abs(value - float(grid[i0])) <= snap:
        return i0, i0, 0.0
    if abs(value - float(grid[i1])) <= snap:
        return i1, i1, 0.0
    frac = (value - float(grid[i0])) / (float(grid[i1]) - float(grid[i0]))
    return i0, i1, float(frac)


def mass_fraction(phi: float, rho_w: float, rho_eg: float) -> float:
    """体积分数（0–1）→ 质量分数（0–1），按 20 °C 端点密度换算。"""
    return phi * rho_eg / (phi * rho_eg + (1.0 - phi) * rho_w)


def volume_fraction(mass: float, rho_w: float, rho_eg: float) -> float:
    """质量分数（0–1）→ 体积分数（0–100 vol%），按 20 °C 端点密度换算。"""
    return 100.0 * mass * rho_w / (rho_eg * (1.0 - mass) + mass * rho_w)


def quality_envelope(
    vol_grid: np.ndarray,
    t_grid: np.ndarray,
    quality: np.ndarray,
    valid: np.ndarray,
    limit: int,
) -> np.ndarray:
    """现算每浓度满足 ``quality <= limit`` 的温度包络，返回 ``(n_vol, 2)`` 的 min/max °C。

    不满足条件的浓度行填 NaN；不落盘、不缓存。
    """
    out = np.full((len(vol_grid), 2), np.nan)
    for i in range(len(vol_grid)):
        mask = valid[i] & (quality[i] <= limit)
        if mask.any():
            out[i] = [float(t_grid[mask].min()), float(t_grid[mask].max())]
    return out
