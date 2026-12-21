"""状态结果对象 ``State``：单工况不可变完整物性快照。"""

from __future__ import annotations

import math
from dataclasses import dataclass, fields

from egasp._properties import PROPERTY_NAMES, PhaseStatus


@dataclass(frozen=True, slots=True)
class State:
    """单工况完整状态。

    ``temperature``、``valid_min``、``valid_max`` 与 ``temperature_unit``
    使用同一温度单位；``valid_min`` / ``valid_max`` 是当前浓度下六物性
    均可用且处于单相区的有效温区（与 ``Mixture.valid_range`` 一致），
    物理冰点/沸点请读取 ``Mixture.freezing_point`` / ``boiling_point``。
    六物性字段顺序与 ``PROPERTY_NAMES`` 一致：``rho, cp, k, mu, h, s``。
    """

    dataset: str
    model_version: str
    temperature_unit: str
    temperature: float
    mass_fraction: float
    volume_fraction: float
    valid_min: float
    valid_max: float
    phase_status: PhaseStatus
    rho: float
    cp: float
    k: float
    mu: float
    h: float
    s: float

    def __post_init__(self) -> None:
        if not isinstance(self.phase_status, PhaseStatus):
            object.__setattr__(self, "phase_status", PhaseStatus(self.phase_status))

    @property
    def values(self) -> tuple[float, ...]:
        """六物性按 ``PROPERTY_NAMES`` 顺序组成的元组。"""
        return (self.rho, self.cp, self.k, self.mu, self.h, self.s)

    def derived(self) -> dict[str, float]:
        """按定义计算派生量 ``nu`` / ``alpha`` / ``pr``。"""
        rho, cp, k, mu = self.rho, self.cp, self.k, self.mu
        if all(math.isfinite(value) for value in (rho, cp, k, mu)) and rho > 0.0 and cp > 0.0 and k > 0.0:
            return {"nu": mu / rho, "alpha": k / (rho * cp), "pr": cp * mu / k}
        nan = float("nan")
        return {"nu": nan, "alpha": nan, "pr": nan}

    def to_dict(self) -> dict[str, float | str]:
        """按字段定义顺序导出字典（六物性顺序同 ``PROPERTY_NAMES``）。"""
        return {field.name: getattr(self, field.name) for field in fields(self)}


assert tuple(State.__dataclass_fields__)[-len(PROPERTY_NAMES) :] == PROPERTY_NAMES

__all__ = ["State"]
