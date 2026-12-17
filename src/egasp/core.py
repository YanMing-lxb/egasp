"""egasp 核心 — TP5 / SR-1 双数据源入口。

``EGASP`` 默认使用 EGW-TP5；传入 ``dataset="sr1"`` 切换到 SR-1。
``prop()`` / ``props()`` 通过 ``compiled.compile_mixture()`` 走同一套
固定浓度表；``fb_props()`` 的相界与质量换算也来自所选数据源。
"""

from __future__ import annotations

import logging

import numpy as np

from egasp.compiled import compile_mixture, get_runtime, normalize_dataset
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


class EGASP:
    """乙二醇水溶液属性查询主类（CLI / Excel / 脚本通用入口）。"""

    def __init__(self, dataset: str = "tp5") -> None:
        self.logger = logging.getLogger(__name__)
        self.dataset = normalize_dataset(dataset)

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
        单位: mu 返回 Pa·s，h 返回 J/kg，s 返回 J/(kg·K)。超范围 raise PropertyOutOfRangeError；
        NaN/Inf raise InvalidInputError。表外/相态无效格返回 NaN。
        """
        egp_key = validate_prop_key(egp_key)
        temp_unit = normalize_temp_unit(temp_unit)
        validate_concentration(float(conc))
        celsius = np.asarray(temp, dtype=np.float64) - (273.15 if temp_unit == "K" else 0.0)
        if not np.all(np.isfinite(celsius)):
            raise InvalidInputError("温度必须是有限数值")
        if np.any(celsius < TEMP_MIN) or np.any(celsius > TEMP_MAX):
            raise PropertyOutOfRangeError(
                float(np.min(celsius) if np.any(celsius < TEMP_MIN) else np.max(celsius)),
                TEMP_MIN,
                TEMP_MAX,
                param="温度",
            )
        cm = compile_mixture(float(conc) * 100.0, self.dataset)
        result = dict(zip(cm.property_names, cm.evaluate(celsius), strict=False))
        value = result[egp_key]
        return float(value) if np.ndim(value) == 0 else value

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
        h 的单位为 J/kg，s 的单位为 J/(kg·K)。
        """
        query_type = normalize_query_type(query_type)
        temp_unit = normalize_temp_unit(temp_unit)
        temp_offset = 273.15 if temp_unit == "K" else 0.0
        celsius = query_temp - temp_offset
        clamp_or_raise(celsius, TEMP_MIN, TEMP_MAX, param="温度")

        mass, volume, freezing, boiling = self.fb_props(query_value, query_type=query_type)

        cm = compile_mixture(volume * 100.0, self.dataset)
        values = dict(zip(cm.property_names, cm.evaluate(celsius), strict=False))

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
        """按浓度查询冰点 / 沸点 / 质量浓度 / 体积浓度，来自所选数据源。"""
        query_type = normalize_query_type(query_type)
        check_finite(query, param="浓度")
        runtime = get_runtime(self.dataset)

        if query_type == "volume":
            volume = validate_concentration(float(query))
            mass = runtime.mass_fraction(volume * 100.0)
        else:
            mass = validate_concentration(float(query))
            volume = runtime.volume_fraction(mass) / 100.0

        # 换算结果必须有限；表外/除零得到 NaN/Inf 在此收口，避免流入吸附与编译。
        check_finite(mass, param="质量浓度")
        check_finite(volume, param="体积浓度")
        if volume < -FRACTION_EPS or volume > 1.0 + FRACTION_EPS:
            raise PropertyOutOfRangeError(volume, 0.0, 1.0, param="浓度 (volume)")
        volume = min(1.0, max(0.0, volume))
        freezing, boiling = runtime.phase_limits(volume * 100.0)
        freezing = None if not np.isfinite(freezing) else float(freezing)
        boiling = None if not np.isfinite(boiling) else float(boiling)
        return (float(mass), float(volume), freezing, boiling)
