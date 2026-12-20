"""状态结果对象 ``State``：单工况完整物性快照。"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, fields

from egasp._contract import PROPERTY_NAMES


@dataclass(frozen=True, slots=True)
class State:
    """单工况完整状态；温度与冰/沸点单位由 ``temp_unit`` 声明。

    六物性字段顺序与 ``PROPERTY_NAMES`` 一致：``rho, cp, h, k, mu, s``。
    ``freezing`` / ``boiling`` 为该浓度下全部物性均可用的单相温区上下界，
    与 ``Mixture.valid_range`` 一致。
    """

    dataset: str
    model_version: str
    temp_unit: str
    temperature: float
    mass_fraction: float
    volume_fraction: float
    freezing: float
    boiling: float
    phase: str
    rho: float
    cp: float
    h: float
    k: float
    mu: float
    s: float

    @property
    def T(self) -> float:
        """当前温度单位下的温度（``temperature`` 的简写）。"""
        return self.temperature

    @property
    def property_names(self) -> tuple[str, ...]:
        return PROPERTY_NAMES

    @property
    def props(self) -> tuple[float, ...]:
        """六物性按 ``PROPERTY_NAMES`` 顺序组成的元组。"""
        return (self.rho, self.cp, self.h, self.k, self.mu, self.s)

    def derived(self) -> dict[str, float]:
        """按定义计算派生量 ``nu`` / ``alpha`` / ``pr``。"""
        rho, cp, k, mu = self.rho, self.cp, self.k, self.mu
        if all(math.isfinite(value) for value in (rho, cp, k, mu)) and rho > 0.0 and cp > 0.0 and k > 0.0:
            return {
                "nu": mu / rho,
                "alpha": k / (rho * cp),
                "pr": cp * mu / k,
            }
        nan = float("nan")
        return {"nu": nan, "alpha": nan, "pr": nan}

    def as_dict(self) -> dict[str, float | str | None]:
        """按字段定义顺序导出字典（六物性顺序同 ``PROPERTY_NAMES``）。"""
        return asdict(self)

    def __getitem__(self, key: str) -> float | str | None:
        if key not in self.__dataclass_fields__:
            raise KeyError(f"unknown field {key!r}; expected one of {tuple(f.name for f in fields(self))}")
        return getattr(self, key)


__all__ = ["State"]
