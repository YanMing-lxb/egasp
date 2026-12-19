"""egasp 核心 — 物性查询主类。

``EGASP`` 提供按名取物性、全量查询与相界/浓度换算接口；``prop()`` / ``props()``
通过 ``compiled.compile_mixture()`` 走同一套固定浓度表。标量温度走无 numpy
的快路径；数组温度才按需加载 numpy。
"""

from __future__ import annotations

import math
from numbers import Real
from typing import TYPE_CHECKING, Any

from egasp.compiled import compile_mixture, get_runtime, normalize_dataset, require_numpy
from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError
from egasp.validate import (
    FRACTION_EPS,
    TEMP_MAX,
    TEMP_MIN,
    check_finite,
    clamp_or_raise,
    normalize_query_type,
    normalize_temp_unit,
    validate_concentration,
    validate_prop_key,
)

if TYPE_CHECKING:
    import numpy as np


def _is_scalar_real(value: object) -> bool:
    return isinstance(value, Real) and not isinstance(value, bool)


class EGASP:
    """乙二醇水溶液属性查询主类（CLI / Excel / 脚本通用入口）。"""

    def __init__(self, dataset: str = "tp5") -> None:
        self.dataset = normalize_dataset(dataset)

    @property
    def logger(self) -> Any:
        """延迟创建 logger：``import egasp`` 与常规标量查询不加载 logging。"""
        import logging

        return logging.getLogger(__name__)

    # -- prop --------------------------------------------------------------

    def prop(
        self,
        temp: float | np.ndarray,
        conc: float,
        egp_key: str,
        temp_unit: str = "C",
    ) -> float | np.ndarray:
        """按指定属性名查询；conc 为体积分数（0–1）。

        temp_unit="C"（默认，摄氏度）/ "K"（开尔文）指定 temp 的单位。
        单位: mu 返回 Pa·s，h 返回 J/kg，s 返回 J/(kg·K)。h/s 以 25 °C 处的非零
        基准 h0/s0（随浓度变化）叠加显热积分，25 °C 处通常不为 0；同一浓度下取差值
        才有物理意义。超范围 raise PropertyOutOfRangeError；NaN/Inf raise InvalidInputError。
        表外/相态无效格返回 NaN。
        """
        egp_key = validate_prop_key(egp_key)
        temp_unit = normalize_temp_unit(temp_unit)
        validate_concentration(float(conc))
        offset = 273.15 if temp_unit == "K" else 0.0
        mixture = compile_mixture(float(conc), self.dataset)
        if _is_scalar_real(temp):
            celsius = float(temp) - offset
            if not math.isfinite(celsius):
                raise InvalidInputError("温度必须是有限数值")
            if celsius < TEMP_MIN or celsius > TEMP_MAX:
                raise PropertyOutOfRangeError(celsius, TEMP_MIN, TEMP_MAX, param="温度")
            return mixture.prop(egp_key, celsius)
        np = require_numpy()
        celsius_arr = np.asarray(temp, dtype=np.float64) - offset
        if not np.all(np.isfinite(celsius_arr)):
            raise InvalidInputError("温度必须是有限数值")
        if celsius_arr.size and (celsius_arr.min() < TEMP_MIN or celsius_arr.max() > TEMP_MAX):
            outlier = float(celsius_arr.min() if celsius_arr.min() < TEMP_MIN else celsius_arr.max())
            raise PropertyOutOfRangeError(outlier, TEMP_MIN, TEMP_MAX, param="温度")
        return mixture.prop(egp_key, celsius_arr)

    # -- props -------------------------------------------------------------

    def props(
        self,
        query_temp: float,
        query_type: str = "volume",
        query_value: float = 0.5,
        temp_unit: str = "C",
    ) -> tuple[
        float | None,
        float | None,
        float | None,
        float | None,
        float,
        float,
        float,
        float,
        float,
        float,
    ]:
        """一次性返回 (mass, volume, freezing, boiling, rho, cp, k, mu, h, s)。

        ``temp_unit`` 为 "C"（默认）/ "K"，决定温度输入以及冰点/沸点的输出单位。
        h 的单位为 J/kg，s 的单位为 J/(kg·K)；二者含 25 °C 处的非零浓度基准 h0/s0，
        25 °C 处通常不为 0，同一浓度下取差值才有物理意义。
        """
        query_type = normalize_query_type(query_type)
        temp_unit = normalize_temp_unit(temp_unit)
        temp_offset = 273.15 if temp_unit == "K" else 0.0
        celsius = query_temp - temp_offset
        clamp_or_raise(celsius, TEMP_MIN, TEMP_MAX, param="温度")

        mass, volume, freezing, boiling = self.fb_props(query_value, query_type=query_type)

        values = get_runtime(self.dataset).props_scalar(volume, celsius)

        if temp_unit == "K":
            freezing = None if freezing is None else freezing + temp_offset
            boiling = None if boiling is None else boiling + temp_offset

        return (
            mass,
            volume,
            freezing,
            boiling,
            float(values["rho"]),
            float(values["cp"]),
            float(values["k"]),
            float(values["mu"]),
            float(values["h"]),
            float(values["s"]),
        )

    # -- fb_props ----------------------------------------------------------

    def fb_props(
        self, query: float, query_type: str = "volume"
    ) -> tuple[float | None, float | None, float | None, float | None]:
        """按浓度查询冰点 / 沸点 / 质量浓度 / 体积浓度。"""
        query_type = normalize_query_type(query_type)
        check_finite(query, param="浓度")
        runtime = get_runtime(self.dataset)

        if query_type == "volume":
            volume = validate_concentration(float(query))
            mass = runtime.mass_fraction(volume)
        else:
            mass = validate_concentration(float(query))
            volume = runtime.volume_fraction(mass)

        # 换算结果必须有限；表外/除零得到 NaN/Inf 在此收口，避免流入吸附与编译。
        check_finite(mass, param="质量浓度")
        check_finite(volume, param="体积浓度")
        if volume < -FRACTION_EPS or volume > 1.0 + FRACTION_EPS:
            raise PropertyOutOfRangeError(volume, 0.0, 1.0, param="浓度 (volume)")
        volume = min(1.0, max(0.0, volume))
        freezing, boiling = runtime.phase_limits(volume)
        freezing = None if not math.isfinite(freezing) else float(freezing)
        boiling = None if not math.isfinite(boiling) else float(boiling)
        return (float(mass), float(volume), freezing, boiling)

    # -- 新增：命名结果 / 相态 / 派生量（见 T9） ----------------------------

    def state(
        self,
        query_temp: float,
        query_type: str = "volume",
        query_value: float = 0.5,
        temp_unit: str = "C",
    ) -> Any:
        """返回命名结果对象 ``State``（含浓度换算、相界、六物性与派生量）。"""
        from egasp.results import State

        query_type = normalize_query_type(query_type)
        temp_unit = normalize_temp_unit(temp_unit)
        temp_offset = 273.15 if temp_unit == "K" else 0.0
        celsius = query_temp - temp_offset
        clamp_or_raise(celsius, TEMP_MIN, TEMP_MAX, param="温度")

        mass, volume, freezing, boiling = self.fb_props(query_value, query_type=query_type)
        runtime = get_runtime(self.dataset)
        values = runtime.props_scalar(volume, celsius)
        phase = runtime.phase(volume, celsius)
        return State(
            dataset=self.dataset,
            temperature_c=float(celsius),
            mass_fraction=float(mass),
            volume_fraction=float(volume),
            freezing_c=freezing,
            boiling_c=boiling,
            phase=phase,
            rho=float(values["rho"]),
            mu=float(values["mu"]),
            cp=float(values["cp"]),
            k=float(values["k"]),
            h=float(values["h"]),
            s=float(values["s"]),
        )

    def phase(
        self,
        query_temp: float,
        query_type: str = "volume",
        query_value: float = 0.5,
        temp_unit: str = "C",
    ) -> str:
        """返回 ``single_phase`` / ``phase_invalid``。"""
        query_type = normalize_query_type(query_type)
        temp_unit = normalize_temp_unit(temp_unit)
        temp_offset = 273.15 if temp_unit == "K" else 0.0
        celsius = query_temp - temp_offset
        clamp_or_raise(celsius, TEMP_MIN, TEMP_MAX, param="温度")
        _, volume, _, _ = self.fb_props(query_value, query_type=query_type)
        return get_runtime(self.dataset).phase(volume, celsius)

    def derived(
        self,
        query_temp: float,
        query_type: str = "volume",
        query_value: float = 0.5,
        temp_unit: str = "C",
    ) -> dict[str, float]:
        """按定义返回派生量 ``nu`` / ``alpha`` / ``pr``（相态无效时为 NaN）。"""
        result: dict[str, float] = {}
        state = self.state(query_temp, query_type=query_type, query_value=query_value, temp_unit=temp_unit)
        rho, mu, cp, k = state.rho, state.mu, state.cp, state.k
        if all(math.isfinite(v) for v in (rho, mu, cp, k)) and rho > 0 and cp > 0 and k > 0:
            result["nu"] = mu / rho
            result["alpha"] = k / (rho * cp)
            result["pr"] = cp * mu / k
        else:
            result["nu"] = result["alpha"] = result["pr"] = float("nan")
        return result
