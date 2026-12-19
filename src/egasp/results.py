"""命名结果对象：``State`` 与 ``props`` / ``fb_props`` 的命名元组。

``State`` 字段固定：数据源、温度（°C）、质量/体积分数、冰点/沸点（°C，缺测为 None）、
相态与六物性。支持属性访问、``state["rho"]`` 下标访问与 ``as_dict()``。
``PropsResult`` / ``FBPropsResult`` 是 ``NamedTuple``，既支持位置解包，也支持字段名访问。
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import NamedTuple


class PropsResult(NamedTuple):
    """``props()`` 的十项结果；字段顺序与历史位置解包保持兼容。"""

    mass: float
    volume: float
    freezing: float | None
    boiling: float | None
    rho: float
    cp: float
    k: float
    mu: float
    h: float
    s: float


class FBPropsResult(NamedTuple):
    """``fb_props()`` 的四项结果：(质量分数, 体积分数, 冰点, 沸点)。"""

    mass: float
    volume: float
    freezing: float | None
    boiling: float | None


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

    def derived(self) -> dict[str, float]:
        """按定义计算派生量 ``nu`` / ``alpha`` / ``pr``（相态无效时为 NaN）。"""
        rho, mu, cp, k = self.rho, self.mu, self.cp, self.k
        if all(math.isfinite(value) for value in (rho, mu, cp, k)) and rho > 0 and cp > 0 and k > 0:
            return {"nu": mu / rho, "alpha": k / (rho * cp), "pr": cp * mu / k}
        nan = float("nan")
        return {"nu": nan, "alpha": nan, "pr": nan}

    def as_dict(self) -> dict[str, float | str | None]:
        return asdict(self)

    def __getitem__(self, key: str) -> float | str | None:
        if key not in self.__dataclass_fields__:
            raise KeyError(f"unknown field {key!r}; expected one of {tuple(self.__dataclass_fields__)}")
        return getattr(self, key)
