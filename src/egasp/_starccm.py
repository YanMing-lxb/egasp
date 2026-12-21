"""Simcenter STAR-CCM+ ``Table(T)`` 物性表导出（CLI 子命令 ``starccm`` / ``ccm`` 的实现）。

导出单个体积分数下的密度、比热容、导热系数与动力黏度，温度列为 SI 开尔文，
直接对应 STAR-CCM+ 材料物性方法 ``Table(T)``。温度网格为覆盖该浓度
``valid_range`` 的**均匀笛卡尔网格**：步长不超过 0.25 K 且两端点精确落在
有效域边界，既保证 STAR-CCM+ 可判定为 Cartesian 表并启用 Cubic Interpolation，
又把行数控制在数百行（直接索引查表，开销可忽略）。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from egasp.exceptions import InvalidInputError
from egasp.mixture import Mixture

if TYPE_CHECKING:
    from collections.abc import Sequence

# 列顺序固定：温度（K）+ STAR-CCM+ Table(T) 需要的四个物性（SI 单位）。
STARCCM_TEMPERATURE_COLUMN = "T_K"
STARCCM_PROPERTY_NAMES: tuple[str, ...] = ("rho", "cp", "k", "mu")
STARCCM_COLUMNS: tuple[str, ...] = (STARCCM_TEMPERATURE_COLUMN, *STARCCM_PROPERTY_NAMES)

# 均匀网格的最大步长（K）：最坏情况（约 72 vol% 冰点附近 μ 极陡区）三次插值
# 相对偏差约 0.2%，常规 30–50 vol% 区间 μ 偏差 < 0.01%，行数约 400–670 行。
STARCCM_MAX_STEP_K = 0.25


@dataclass(frozen=True, slots=True)
class StarccmTableInfo:
    """一次 STAR-CCM+ 物性表导出的摘要信息。"""

    path: Path
    volume_fraction: float
    mass_fraction: float
    temperature_min_k: float
    temperature_max_k: float
    row_count: int
    step_k: float
    columns: tuple[str, ...]


def default_starccm_filename(volume_fraction: float) -> str:
    """默认输出文件名：``egw<体积百分比>.csv``（如 0.5 → ``egw50.csv``）。"""
    return f"egw{volume_fraction * 100:g}.csv"


def build_temperature_grid(
    valid_range_k: tuple[float, float],
    *,
    max_step_k: float = STARCCM_MAX_STEP_K,
) -> tuple[tuple[float, ...], float]:
    """在有效域两端点之间生成等间距温度网格（K）。

    区间数取 ``ceil((hi - lo) / max_step_k)``，因此实际步长不超过
    ``max_step_k``，且首末点精确等于 ``lo`` / ``hi``；所有相邻间隔相等，
    对应 STAR-CCM+ 的 Cartesian（等距）表格式，可开启立方插值。
    """
    lo, hi = (float(valid_range_k[0]), float(valid_range_k[1]))
    if not (math.isfinite(lo) and math.isfinite(hi) and hi > lo):
        raise InvalidInputError(f"有效温度范围非法: {valid_range_k!r}", value=valid_range_k)
    if not (math.isfinite(max_step_k) and max_step_k > 0):
        raise InvalidInputError(f"温度步长必须是有限正数，得到 {max_step_k!r}", value=max_step_k)
    intervals = max(2, math.ceil((hi - lo) / max_step_k))
    step = (hi - lo) / intervals
    temperatures = tuple(lo + index * step for index in range(intervals)) + (hi,)
    return temperatures, step


def write_starccm_table(
    volume_fraction: float,
    output: str | Path,
    *,
    max_step_k: float = STARCCM_MAX_STEP_K,
) -> StarccmTableInfo:
    """按体积分数导出一张 STAR-CCM+ ``Table(T)`` CSV 物性表。

    参数
    ----
    volume_fraction:
        体积分数（0–1 小数，0.5 即 50 vol%）；仅支持 TP5 数据集。
    output:
        输出 CSV 路径；UTF-8 编码、LF 换行、ASCII 表头。
    max_step_k:
        均匀温度网格的最大步长（K），默认 0.25 K。
    """
    mix = Mixture(volume_fraction, fraction_type="volume", dataset="tp5", temperature_unit="K")
    temperatures, step_k = build_temperature_grid(mix.valid_range, max_step_k=max_step_k)
    path = Path(output)
    lines = [",".join(STARCCM_COLUMNS)]
    for temperature in temperatures:
        values = [repr(float(mix.property(name, temperature))) for name in STARCCM_PROPERTY_NAMES]
        lines.append(",".join((repr(float(temperature)), *values)))
    try:
        with path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(lines) + "\n")
    except OSError as exc:
        raise InvalidInputError(f"无法写入输出文件 {path}: {exc}") from exc
    return StarccmTableInfo(
        path=path,
        volume_fraction=float(mix.volume_fraction),
        mass_fraction=float(mix.mass_fraction),
        temperature_min_k=temperatures[0],
        temperature_max_k=temperatures[-1],
        row_count=len(temperatures),
        step_k=step_k,
        columns=STARCCM_COLUMNS,
    )


def read_starccm_table(path: str | Path) -> tuple[tuple[str, ...], list[Sequence[str]]]:
    """读取本模块导出的 CSV（测试/校验辅助用），返回表头与数据行字符串列表。"""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    if not lines:
        return (), []
    header = tuple(lines[0].split(","))
    return header, [line.split(",") for line in lines[1:]]


__all__ = [
    "STARCCM_COLUMNS",
    "STARCCM_MAX_STEP_K",
    "STARCCM_PROPERTY_NAMES",
    "STARCCM_TEMPERATURE_COLUMN",
    "StarccmTableInfo",
    "build_temperature_grid",
    "default_starccm_filename",
    "read_starccm_table",
    "write_starccm_table",
]
