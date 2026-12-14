"""运行时表共享纯函数内核。

``RuntimeAdapter`` 与两份数据包内的 ``runtime_reader.py`` 共用同一套
节点吸附、双线性混合、质量↔体积换算、质量包络与焓积分逻辑。本模块只放
无状态纯函数：越界 / 非有限输入的异常或 NaN 约定由各调用方自行决定，
不在此处抛出库级异常。
"""

from __future__ import annotations

from typing import Final

import numpy as np

# 浓度节点吸附容差（vol%）与温度节点吸附容差（°C）。
VOL_SNAP: Final = 1e-3
T_SNAP: Final = 1e-12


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


def t_bracket(t0: float, dt: float, count: int, value: float, snap: float = T_SNAP) -> tuple[int, int, float]:
    """返回相邻温度节点 ``(j0, j1, frac)``；命中节点时权重为 0。

    调用方须先完成有限性与范围校验；本函数不判断越界。
    """
    pos = (float(value) - t0) / dt
    j0 = int(np.clip(int(np.floor(pos)), 0, count - 2))
    frac = float(pos - j0)
    if abs(frac) <= snap:
        return j0, j0, 0.0
    if abs(frac - 1.0) <= snap:
        return j0 + 1, j0 + 1, 0.0
    return j0, j0 + 1, frac


def blend(y0: float, y1: float, frac: float) -> float:
    """零权重时直接返回端点值，避免 ``0 * NaN`` 污染结果。"""
    if frac == 0.0:
        return float(y0)
    if frac == 1.0:
        return float(y1)
    return float(y0 + frac * (y1 - y0))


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


def cp_integral(t_grid: np.ndarray, cp: np.ndarray, target: float) -> float:
    """按 cp 行从 0 °C 梯形积分到 ``target`` °C。

    目标 0 °C 返回 0；积分区间含无效格（NaN/Inf）时返回 NaN，不给出部分
    积分焓值。负温段积分结果取负号。调用方须先完成温度范围校验。
    """
    if target == 0.0:
        return 0.0
    if target > 0:
        xs = np.concatenate(([0.0], t_grid[(t_grid > 0) & (t_grid < target)], [target]))
    else:
        xs = np.concatenate(([target], t_grid[(t_grid > target) & (t_grid < 0)], [0.0]))
    ys = np.interp(xs, t_grid, cp)
    if not np.all(np.isfinite(ys)):
        return float("nan")
    area = float(np.trapezoid(ys, xs))
    return area if target > 0 else -area
