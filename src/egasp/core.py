"""egasp 核心 — 旧 API 保留 + compiled 内核桥接。

EGASP 类为 CLI / Excel / 脚本的主入口。prop() / props() 内部完全委托
compiled.compile_mixture()；fb_props() 保持 legacy 路径（需要质量↔体积双向查询）。
对外签名（prop / props / fb_props / concentration_type_to_chinese）保持完全兼容。
"""

from __future__ import annotations

import bisect
import logging
from typing import Any

import numpy as np

from egasp.compiled import compile_mixture
from egasp.data.egasp_data import (
    _FB_RAW_MASS_SORTED,
    _FB_RAW_VOL_SORTED,
    EGP,
)
from egasp.exceptions import (
    EGASPError,
    InvalidInputError,
    MissingPropertyDataError,
    PropertyOutOfRangeError,
)
from egasp.validate import (
    TEMP_MAX,
    TEMP_MIN,
    check_finite,
    clamp_or_raise,
    normalize_query_type,
    normalize_temp_unit,
    validate_concentration,
    validate_prop_key,
)

# ---------------------------------------------------------------------------
# 底层插值工具（fb_props / logging 辅助共用）
# ---------------------------------------------------------------------------


def _interpolate_linear_static(x1: float, y1: float, x2: float, y2: float, x: float) -> float:
    """纯数学线性插值。"""
    if x1 == x2:
        raise EGASPError(f"插值节点间距为零 x1={x1}, x2={x2}")
    return y1 + (y2 - y1) * (x - x1) / (x2 - x1)


def _fb_value(row: list[Any], col: int) -> float | None:
    """fb 节点取值；缺值（None / NaN）归一为 None。"""
    value = row[col]
    if value is None:
        return None
    return None if np.isnan(float(value)) else float(value)


# ---------------------------------------------------------------------------
# EGASP 类 — 旧公共 API 保持不变
# ---------------------------------------------------------------------------


class EGASP:
    """乙二醇水溶液属性查询主类（CLI / Excel / 脚本通用入口）。

    对外签名与旧版完全兼容：prop() / props() / fb_props() / concentration_type_to_chinese()。
    内部 prop/props 完全委托 compiled.compile_mixture() — 单一计算内核。
    """

    _PROP_KEYS: tuple[str, ...] = ("rho", "cp", "h", "k", "mu")

    _TYPE_LABEL: dict[str, str] = {
        "volume": "体积浓度",
        "mass": "质量浓度",
    }

    def __init__(self) -> None:
        self.logger = logging.getLogger(__name__)

    # -- 公开静态工具 -------------------------------------------------------

    @staticmethod
    def concentration_type_to_chinese(concentration_type: str) -> str:
        """'volume'/'v'/'mass'/'m' → 中文标签。"""
        label = EGASP._TYPE_LABEL.get(concentration_type.lower())
        if label is None:
            raise InvalidInputError(f"不支持的浓度类型: {concentration_type}，支持的类型有: volume/v, mass/m")
        return label

    # -- prop（compiled 内核委托）--------------------------------------------

    def prop(
        self,
        temp: float | np.ndarray,
        conc: float,
        egp_key: str,
        temp_unit: str = "C",
    ) -> float | np.ndarray:
        """旧 API — 按指定属性名查询。

        完全委托 compiled.compile_mixture()，返回值为 float 或 ndarray。
        temp_unit="C"（默认，摄氏度）/ "K"（开尔文）指定 temp 的单位。
        单位: mu 返回 Pa·s（与 compiled 内核一致）。
        超范围 raise PropertyOutOfRangeError；NaN/Inf raise InvalidInputError。
        """
        egp_key = validate_prop_key(egp_key)
        cm = compile_mixture(float(conc), temp_unit)
        # compiled 的单属性方法已处理 scalar/array 自动分支
        return getattr(cm, egp_key)(temp)

    # -- props（compiled 内核委托，一次 evaluate）---------------------------

    def props(
        self,
        query_temp: float,
        query_type: str = "volume",
        query_value: float = 0.5,
        temp_unit: str = "C",
    ) -> tuple[Any, ...]:
        """旧 API — 一次性返回所有属性。

        顺序: (mass, volume, freezing, boiling, rho, cp, k, mu, h) — legacy 兼容。
        内部一次 cm.evaluate() 取五属性。``temp_unit`` 为 "C"（默认）/ "K"，
        决定温度输入以及冰点 / 沸点的输出单位。
        """
        query_type = normalize_query_type(query_type)
        temp_unit = normalize_temp_unit(temp_unit)
        # 有效域以 °C 为准；K 输入先折算回 °C 做边界检查，再保留原值交给内核
        temp_offset = 273.15 if temp_unit == "K" else 0.0
        celsius = round(query_temp - temp_offset, 6)
        query_temp = clamp_or_raise(celsius, TEMP_MIN, TEMP_MAX, param="温度") + temp_offset

        # 先在 fb 域（0.00–0.95）完成质量↔体积换算，再按五物性体积域 0.1–0.9 判界
        mass, volume, freezing, boiling = self.fb_props(query_value, query_type=query_type)
        validate_concentration(volume)

        cm = compile_mixture(float(volume), temp_unit)
        result = cm.evaluate(float(query_temp))  # (5,)
        rho = float(result[0])
        cp = float(result[1])
        h = float(result[2])
        k = float(result[3])
        mu = float(result[4])

        # fb_props 返回的冰点 / 沸点恒为 °C；K 模式下补偏移量
        if temp_unit == "K":
            offset = 273.15
            freezing = None if freezing is None else freezing + offset
            boiling = None if boiling is None else boiling + offset

        return (mass, volume, freezing, boiling, rho, cp, k, mu, h)

    # -- fb_props（legacy 路径 — 需要质量↔体积双向查询）---------------------

    def fb_props(
        self, query: float, query_type: str = "volume"
    ) -> tuple[float | None, float | None, float | None, float | None]:
        """按浓度查询冰点 / 沸点 / 质量浓度 / 体积浓度。"""
        query_type = normalize_query_type(query_type)
        check_finite(query, param="浓度")

        data = EGP.get("fb")
        if data is None:
            raise MissingPropertyDataError(message="数据库无冰点/沸点数据")

        arr = _FB_RAW_VOL_SORTED if query_type == "volume" else _FB_RAW_MASS_SORTED
        sort_key = 1 if query_type == "volume" else 0
        sorted_values = arr[:, sort_key]

        if query < float(sorted_values[0]) or query > float(sorted_values[-1]):
            lo, hi = float(sorted_values[0]), float(sorted_values[-1])
            raise PropertyOutOfRangeError(float(query), lo, hi, param=f"浓度 ({query_type})")

        # 节点精确命中：直接取节点值，不被相邻节点缺值阻断（与 compiled 层对齐）
        hit = np.flatnonzero(np.isclose(sorted_values, query))
        if hit.size > 0:
            row = arr[int(hit[0])]
            return (_fb_value(row, 0), _fb_value(row, 1), _fb_value(row, 2), _fb_value(row, 3))

        idx = bisect.bisect_left(sorted_values, float(query))
        idx = max(1, min(idx, len(arr) - 1))
        prev, curr = arr[idx - 1], arr[idx]

        if query_type == "volume":
            mass = _interp_or_none(prev[1], _fb_value(prev, 0), curr[1], _fb_value(curr, 0), float(query))
            volume = float(query)
            freezing = _interp_or_none(prev[1], _fb_value(prev, 2), curr[1], _fb_value(curr, 2), float(query))
            boiling = _interp_or_none(prev[1], _fb_value(prev, 3), curr[1], _fb_value(curr, 3), float(query))
        else:
            volume = _interp_or_none(prev[0], _fb_value(prev, 1), curr[0], _fb_value(curr, 1), float(query))
            mass = float(query)
            freezing = _interp_or_none(prev[0], _fb_value(prev, 2), curr[0], _fb_value(curr, 2), float(query))
            boiling = _interp_or_none(prev[0], _fb_value(prev, 3), curr[0], _fb_value(curr, 3), float(query))

        self._log_fb_missing_warnings(prev, curr, query_type)
        return (mass, volume, freezing, boiling)

    # -- 日志辅助 -----------------------------------------------------------

    def _log_fb_missing_warnings(self, lo_row: tuple[Any, ...], hi_row: tuple[Any, ...], query_type: str) -> None:
        field_names = ["质量浓度", "体积浓度", "冰点", "沸点"]
        for col, name in enumerate(field_names):
            if None in (_fb_value(lo_row, col), _fb_value(hi_row, col)):
                lo_key = 1 if query_type == "volume" else 0
                self.logger.warning(
                    "数据库在%s %s ~ %s 范围内 %s 数据缺失",
                    self.concentration_type_to_chinese(query_type),
                    lo_row[lo_key],
                    hi_row[lo_key],
                    name,
                )


# ---------------------------------------------------------------------------
# fb_props 内部插值的 None-safe helper
# ---------------------------------------------------------------------------


def _interp_or_none(x1: Any, y1: Any, x2: Any, y2: Any, x: float) -> float | None:
    """任何 y 端为 None 时直接返回 None。"""
    if y1 is None or y2 is None:
        return None
    return _interpolate_linear_static(float(x1), float(y1), float(x2), float(y2), x)
