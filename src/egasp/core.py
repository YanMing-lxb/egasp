"""egasp 核心 — 物性查询主类。

``EGASP`` 提供按名取物性、全量查询与相界/浓度换算接口；``prop()`` / ``props()``
通过 ``compiled.compile_mixture()`` 走同一套固定浓度表。标量温度走无 numpy
的快路径；数组温度才按需加载 numpy。``props()`` / ``fb_props()`` 返回命名元组，
``state()`` 返回 ``State`` 数据类。
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from egasp.compiled import compile_mixture, get_runtime, normalize_dataset, require_numpy
from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError
from egasp.results import FBPropsResult, PropsResult, State
from egasp.validate import (
    FRACTION_EPS,
    TEMP_MAX,
    TEMP_MIN,
    check_finite,
    clamp_or_raise,
    is_scalar_real,
    normalize_query_type,
    normalize_temp_unit,
    require_scalar_real,
    temperature_offset,
    validate_concentration,
    validate_prop_key,
)

if TYPE_CHECKING:
    import numpy as np

    from egasp.data.runtime_adapter import RuntimeAdapter

# 六物性在 State / property_names / JSON 中的统一顺序
_PROPERTY_ORDER = ("rho", "mu", "cp", "k", "h", "s")


def _resolve_temperature(query_temp: float, temp_unit: str) -> tuple[float, str]:
    """规范化温度单位并换算/校验为摄氏度，返回 (摄氏度, 规范化单位)。"""
    unit = normalize_temp_unit(temp_unit)
    value = require_scalar_real(query_temp, param="温度")
    celsius = value - temperature_offset(unit)
    clamp_or_raise(celsius, TEMP_MIN, TEMP_MAX, param="温度")
    return celsius, unit


def _convert_fraction(runtime: RuntimeAdapter, query: float, query_type: str) -> tuple[float, float]:
    """按查询口径把浓度换算为 (质量分数, 体积分数)，并吸附往返端点偏差。"""
    value = require_scalar_real(query, param="浓度")
    if query_type == "volume":
        volume = validate_concentration(value)
        mass = runtime.mass_fraction(volume)
    else:
        mass = validate_concentration(value)
        volume = runtime.volume_fraction(mass)

    # 换算结果必须有限；表外/除零得到 NaN/Inf 在此收口，避免流入吸附与编译。
    check_finite(mass, param="质量浓度")
    check_finite(volume, param="体积浓度")
    if volume < -FRACTION_EPS or volume > 1.0 + FRACTION_EPS:
        raise PropertyOutOfRangeError(volume, 0.0, 1.0, param="浓度 (volume)")
    return float(mass), min(1.0, max(0.0, volume))


def _finite_or_none(value: float) -> float | None:
    """相界缺测（NaN/Inf）统一为 None，供 PropsResult / FBPropsResult 使用。"""
    return float(value) if math.isfinite(value) else None


def _phase_from_limits(freezing: float | None, boiling: float | None, celsius: float) -> str:
    """按已求得的冰点/沸点（°C，缺测为 None）判定相态。"""
    if freezing is None or boiling is None:
        return "phase_invalid"
    if not (math.isfinite(freezing) and math.isfinite(boiling)):
        return "phase_invalid"
    return "single_phase" if freezing - 1e-9 <= celsius <= boiling + 1e-9 else "phase_invalid"


def _convert_phase_units(result: FBPropsResult, unit: str) -> FBPropsResult:
    """把冰点/沸点从 °C 换算到目标温度单位；其余字段不变。"""
    if unit != "K":
        return result
    offset = temperature_offset(unit)
    freezing = None if result.freezing is None else result.freezing + offset
    boiling = None if result.boiling is None else result.boiling + offset
    return FBPropsResult(result.mass, result.volume, freezing, boiling)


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
        *,
        query_type: str = "volume",
    ) -> float | np.ndarray:
        """按指定属性名查询；``query_type`` 指定 ``conc`` 是体积分数还是质量分数。

        ``temp_unit="C"``（默认，摄氏度）/ ``"K"``（开尔文）指定 ``temp`` 的单位。
        单位: mu 返回 Pa·s，h 返回 J/kg，s 返回 J/(kg·K)。h/s 以 25 °C 处的非零
        基准 h0/s0（随浓度变化）叠加显热积分，25 °C 处通常不为 0；同一浓度下取差值
        才有物理意义。超范围 raise PropertyOutOfRangeError；NaN/Inf raise InvalidInputError。
        表外/相态无效格返回 NaN。``temp`` 可为标量或数组（数组需要 numpy）。
        """
        egp_key = validate_prop_key(egp_key)
        unit = normalize_temp_unit(temp_unit)
        offset = temperature_offset(unit)
        qt = normalize_query_type(query_type)
        if qt == "volume":
            volume = validate_concentration(require_scalar_real(conc, param="浓度"))
        else:
            _, volume = _convert_fraction(get_runtime(self.dataset), conc, qt)
        mixture = compile_mixture(volume, self.dataset)
        if is_scalar_real(temp):
            celsius = clamp_or_raise(require_scalar_real(temp, param="温度") - offset, TEMP_MIN, TEMP_MAX, param="温度")
            return mixture.prop(egp_key, celsius)
        np = require_numpy()
        raw = np.asarray(temp)
        if raw.dtype.kind not in "iuf":
            raise InvalidInputError(f"温度必须是实数或实数数组，得到 {temp!r}", value=temp)
        celsius_arr = raw.astype(np.float64, copy=False) - offset
        return mixture.prop(egp_key, celsius_arr)

    # -- props -------------------------------------------------------------

    def props(
        self,
        query_temp: float,
        query_type: str = "volume",
        query_value: float = 0.5,
        temp_unit: str = "C",
    ) -> PropsResult:
        """一次性返回 ``PropsResult(mass, volume, freezing, boiling, rho, cp, k, mu, h, s)``。

        返回对象为 ``NamedTuple``：既可按位置解包，也可按字段名访问。
        ``temp_unit`` 为 "C"（默认）/ "K"，决定温度输入以及冰点/沸点的输出单位。
        h 的单位为 J/kg，s 的单位为 J/(kg·K)；二者含 25 °C 处的非零浓度基准 h0/s0，
        25 °C 处通常不为 0，同一浓度下取差值才有物理意义。温度只接受标量。
        """
        query_type = normalize_query_type(query_type)
        celsius, unit = _resolve_temperature(query_temp, temp_unit)
        runtime = get_runtime(self.dataset)
        mass, volume = _convert_fraction(runtime, query_value, query_type)
        freezing_c, boiling_c, values = runtime.phase_and_props_scalar(volume, celsius)
        freezing = _finite_or_none(freezing_c)
        boiling = _finite_or_none(boiling_c)

        if unit == "K":
            offset = temperature_offset(unit)
            freezing = None if freezing is None else freezing + offset
            boiling = None if boiling is None else boiling + offset

        return PropsResult(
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
        self,
        query: float,
        query_type: str = "volume",
        *,
        temp_unit: str = "C",
    ) -> FBPropsResult:
        """按浓度查询 ``FBPropsResult(mass, volume, freezing, boiling)``。

        ``temp_unit`` 为 "C"（默认）/ "K"，只决定冰点/沸点的输出单位，不影响浓度换算。
        """
        unit = normalize_temp_unit(temp_unit)
        result = self._fb_props(query, normalize_query_type(query_type))
        return _convert_phase_units(result, unit)

    def _fb_props(self, query: float, query_type: str) -> FBPropsResult:
        """``fb_props`` 的主体；``query_type`` 须已规范化，冻/沸点始终为 °C。"""
        runtime = get_runtime(self.dataset)
        mass, volume = _convert_fraction(runtime, query, query_type)
        freezing, boiling = runtime.phase_limits(volume)
        return FBPropsResult(mass, volume, _finite_or_none(freezing), _finite_or_none(boiling))

    # -- 命名结果 / 相态 / 派生量 -------------------------------------------

    def state(
        self,
        query_temp: float,
        query_type: str = "volume",
        query_value: float = 0.5,
        temp_unit: str = "C",
    ) -> State:
        """返回命名结果对象 ``State``（含浓度换算、相界、六物性与派生量方法）。"""
        query_type = normalize_query_type(query_type)
        celsius, _ = _resolve_temperature(query_temp, temp_unit)
        runtime = get_runtime(self.dataset)
        mass, volume = _convert_fraction(runtime, query_value, query_type)
        freezing_c, boiling_c, values = runtime.phase_and_props_scalar(volume, celsius)
        freezing = _finite_or_none(freezing_c)
        boiling = _finite_or_none(boiling_c)
        return State(
            dataset=self.dataset,
            temperature_c=float(celsius),
            mass_fraction=mass,
            volume_fraction=volume,
            freezing_c=freezing,
            boiling_c=boiling,
            phase=_phase_from_limits(freezing, boiling, celsius),
            **{name: float(values[name]) for name in _PROPERTY_ORDER},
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
        celsius, _ = _resolve_temperature(query_temp, temp_unit)
        _, _, freezing, boiling = self._fb_props(query_value, query_type)
        return _phase_from_limits(freezing, boiling, celsius)

    def derived(
        self,
        query_temp: float,
        query_type: str = "volume",
        query_value: float = 0.5,
        temp_unit: str = "C",
    ) -> dict[str, float]:
        """按定义返回派生量 ``nu`` / ``alpha`` / ``pr``（相态无效时为 NaN）。"""
        return self.state(query_temp, query_type=query_type, query_value=query_value, temp_unit=temp_unit).derived()
