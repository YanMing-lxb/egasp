"""命名结果对象：``State``。

字段固定：数据源、温度（°C）、质量/体积分数、冰点/沸点（°C，缺测为 None）、
相态与六物性。支持属性访问、``state["rho"]`` 下标访问与 ``as_dict()``。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Final

_FIELD_NAMES: Final[tuple[str, ...]] = (
    "dataset",
    "temperature_c",
    "mass_fraction",
    "volume_fraction",
    "freezing_c",
    "boiling_c",
    "phase",
    "rho",
    "mu",
    "cp",
    "k",
    "h",
    "s",
)


@dataclass(frozen=True)
class State:
    """单工况查询结果；所有温度与冰沸点均为 °C。"""

    dataset: str
    temperature_c: float
    mass_fraction: float
    volume_fraction: float
    freezing_c: float | None
    boiling_c: float | None
    phase: str
    rho: float
    mu: float
    cp: float
    k: float
    h: float
    s: float

    @property
    def property_names(self) -> tuple[str, ...]:
        return ("rho", "mu", "cp", "k", "h", "s")

    @property
    def props(self) -> tuple[float, float, float, float, float, float]:
        """六物性按 (rho, mu, cp, k, h, s) 顺序的元组。"""
        return (self.rho, self.mu, self.cp, self.k, self.h, self.s)

    def as_dict(self) -> dict[str, float | str | None]:
        return asdict(self)

    def __getitem__(self, key: str) -> float | str | None:
        if key not in _FIELD_NAMES:
            raise KeyError(f"unknown field {key!r}; expected one of {_FIELD_NAMES}")
        return getattr(self, key)
