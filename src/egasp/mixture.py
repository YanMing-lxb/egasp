"""固定浓度物性句柄 ``Mixture``：egasp 的唯一公共 API。

一个 ``Mixture`` 实例对应固定浓度与温度单位；构造时一次校验并缓存有效域、
相界与内核，并绑定该浓度的预编译求值器。标量路径只依赖标准库；数组与批量
路径按需加载 numpy。
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from egasp._contract import DOMAIN_TOL, KELVIN_OFFSET, PROPERTY_NAMES
from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError, RuntimeDataError
from egasp.kernel import check_concentration_bounds, get_kernel
from egasp.results import State
from egasp.validate import (
    FRACTION_EPS,
    check_finite,
    is_scalar_real,
    normalize_fraction_type,
    normalize_property_name,
    normalize_temp_unit,
    require_scalar_real,
    temperature_offset,
    validate_concentration,
)

if TYPE_CHECKING:
    import numpy as np

_NUMPY_HINT = "egasp 的数组/批量接口需要 numpy：请安装 egasp[array] 或 numpy"
_NEWTON_TOL = 1e-11
_NEWTON_MAX_ITER = 60


def _require_numpy() -> Any:
    try:
        import numpy as np
    except Exception as exc:  # pragma: no cover - 取决于运行环境
        raise ImportError(_NUMPY_HINT) from exc
    return np


def _normalize_names(names: Any) -> tuple[str, ...]:
    if names is None:
        return PROPERTY_NAMES
    if isinstance(names, str):
        candidates: tuple[Any, ...] = (names,)
    else:
        try:
            candidates = tuple(names)
        except TypeError as exc:
            raise InvalidInputError(f"names 必须是物性名序列，得到 {names!r}", value=names) from exc
    return tuple(normalize_property_name(name) for name in candidates)


class Mixture:
    """固定浓度、固定温度单位的气液单相物性句柄。"""

    __slots__ = (
        "_bound",
        "_domain_lo_c",
        "_domain_hi_c",
        "_kernel",
        "_last_T_by_coord",
        "_mass",
        "_offset",
        "_coord_bounds_cache",
        "dataset",
        "model_version",
        "temp_unit",
        "volume_fraction",
        "mass_fraction",
        "phase_limits",
        "valid_range",
    )

    def __init__(
        self,
        concentration: float,
        *,
        fraction_type: str = "volume",
        dataset: str = "tp5",
        temp_unit: str = "C",
    ) -> None:
        unit = normalize_temp_unit(temp_unit)
        ftype = normalize_fraction_type(fraction_type)
        value = validate_concentration(require_scalar_real(concentration, param="浓度"))
        kernel = get_kernel(dataset)
        if ftype == "volume":
            volume = float(value)
            mass = float(kernel.volume_to_mass(volume))
            bounds = kernel.volume_bounds
        else:
            mass = float(value)
            volume = float(kernel.mass_to_volume(mass))
            bounds = kernel.mass_bounds
        check_finite(mass, param="质量浓度")
        check_finite(volume, param="体积浓度")
        if volume < -FRACTION_EPS or volume > 1.0 + FRACTION_EPS:
            raise PropertyOutOfRangeError(volume, 0.0, 1.0, param="体积浓度")
        check_concentration_bounds(
            float(value),
            (bounds[0], bounds[1]),
            param="体积分数" if ftype == "volume" else "质量分数",
        )

        bound = kernel.bind(mass)
        lo_c, hi_c = bound.valid_lo_c, bound.valid_hi_c
        if not (math.isfinite(lo_c) and math.isfinite(hi_c) and lo_c <= hi_c):
            lo_b, hi_b = bounds
            raise PropertyOutOfRangeError(float(value), lo_b, hi_b, param="浓度")
        phase_fr, phase_bo = kernel.model.phase_limits(mass)
        if not (math.isfinite(phase_fr) and math.isfinite(phase_bo)):
            lo_b, hi_b = bounds
            raise PropertyOutOfRangeError(float(value), lo_b, hi_b, param="浓度")

        offset = temperature_offset(unit)
        self.dataset = kernel.dataset
        self.model_version = kernel.model_version
        self.temp_unit = unit
        self.volume_fraction = min(1.0, max(0.0, volume))
        self.mass_fraction = mass
        self._kernel = kernel
        self._bound = bound
        self._offset = offset
        self._mass = mass
        self._domain_lo_c, self._domain_hi_c = kernel.temperature_domain_c
        self.valid_range = (lo_c + offset, hi_c + offset)
        self.phase_limits = (float(phase_fr) + offset, float(phase_bo) + offset)
        self._last_T_by_coord: dict[str, float] = {}
        self._coord_bounds_cache: dict[str, tuple[float, float]] = {}

    # -- 元数据与边界 -------------------------------------------------------

    @property
    def metadata(self) -> Any:
        """只读模型元数据（含覆盖、相界锚点、参考态与质量标记）。"""
        return self._kernel.metadata

    @property
    def reference_pressure_kpa(self) -> float | None:
        """相界曲面/模型参考压力（kPa）；模型不含压力维度。"""
        return self._kernel.reference_pressure_kpa

    @property
    def temperature_domain(self) -> tuple[float, float]:
        """模型数据域的温度上下界（当前单位；不含相界与逐物性覆盖交集）。"""
        return (
            self._domain_lo_c + self._offset,
            self._domain_hi_c + self._offset,
        )

    @property
    def freezing_point(self) -> float:
        """物理冰点（相界曲面插值，当前单位）。"""
        return self.phase_limits[0]

    @property
    def boiling_point(self) -> float:
        """物理沸点（相界曲面插值，当前单位）。"""
        return self.phase_limits[1]

    # -- 标量/数组温度准备 --------------------------------------------------

    def _celsius_scalar(self, T: Any) -> tuple[float, float]:
        """校验标量温度并换算为 °C，返回 ``(原值, 摄氏值)``。"""
        if type(T) is float:
            value = T
        elif type(T) is int:
            value = float(T)
        elif isinstance(T, bool):
            raise InvalidInputError(
                f"温度必须是标量实数，得到 {T!r}；数组/批量查询请使用 Mixture.evaluate()/temperature()",
                value=T,
            )
        else:
            value = check_finite(require_scalar_real(T, param="温度"), param="温度")
        if not math.isfinite(value):
            raise InvalidInputError(f"温度 必须是有限数值，得到 {value!r}", value=value)
        celsius = value - self._offset
        lo = self._bound.valid_lo_c
        hi = self._bound.valid_hi_c
        if celsius < lo - DOMAIN_TOL or celsius > hi + DOMAIN_TOL:
            raise PropertyOutOfRangeError(value, self.valid_range[0], self.valid_range[1], param="温度")
        if celsius < lo:
            celsius = lo
        elif celsius > hi:
            celsius = hi
        return value, celsius

    def _celsius_array(self, T: Any) -> Any:
        """校验数组温度并换算为 °C（返回 float64 ndarray）。"""
        np = _require_numpy()
        raw = np.asarray(T)
        if raw.dtype.kind not in "iuf":
            raise InvalidInputError(f"温度必须是实数或实数数组，得到 {T!r}", value=T)
        arr = raw.astype(np.float64, copy=False)
        if arr.size:
            if not bool(np.isfinite(arr).all()):
                raise InvalidInputError("温度必须是有限数值", value=T)
            offset = self._offset
            low = float(arr.min()) - offset
            high = float(arr.max()) - offset
            lo = self._bound.valid_lo_c
            hi = self._bound.valid_hi_c
            if low < lo - DOMAIN_TOL or high > hi + DOMAIN_TOL:
                outlier = float(arr.min()) if low < lo - DOMAIN_TOL else float(arr.max())
                raise PropertyOutOfRangeError(outlier, self.valid_range[0], self.valid_range[1], param="温度")
            celsius = arr - offset if offset else arr
            if low < lo or high > hi:
                celsius = np.clip(celsius, lo, hi)
            return celsius
        return arr - self._offset if self._offset else arr

    # -- 权威物性接口 --------------------------------------------------------

    def evaluate(self, T: Any, *, names: Any = None) -> np.ndarray:
        """按 ``PROPERTY_NAMES`` 行序（或指定 ``names`` 子集）一次求多物性。

        返回 C 连续 ndarray，形状 ``(len(names), *T.shape)``；标量 T 形状为
        ``(len(names),)``。``names`` 默认六物性全算。
        """
        prop_names = _normalize_names(names)
        np = _require_numpy()
        if is_scalar_real(T):
            _, celsius = self._celsius_scalar(T)
            rows = self._bound.eval_props_scalar(prop_names, celsius)
            return np.asarray(rows, dtype=np.float64)
        raw = np.asarray(T)
        if raw.ndim == 0 and raw.dtype.kind in "iuf":
            _, celsius = self._celsius_scalar(float(raw))
            rows = self._bound.eval_props_scalar(prop_names, celsius)
            return np.asarray(rows, dtype=np.float64)
        celsius = self._celsius_array(T)
        if celsius.size == 0:
            return np.empty((len(prop_names), *celsius.shape), dtype=np.float64)
        flat = np.ascontiguousarray(celsius, dtype=np.float64).reshape(-1)
        rows = self._bound.eval_props_many(prop_names, flat)
        return rows.reshape((len(prop_names), *celsius.shape))

    def prop(self, name: str, T: Any) -> float | np.ndarray:
        """单物性查询：标量走纯 Python 快路径，数组返回同形状 ndarray。"""
        prop_name = normalize_property_name(name)
        if type(T) is float:
            value = T
            celsius = value - self._offset
            if not math.isfinite(celsius):
                raise InvalidInputError(f"温度 必须是有限数值，得到 {value!r}", value=value)
            lo = self._bound.valid_lo_c
            hi = self._bound.valid_hi_c
            if celsius < lo - DOMAIN_TOL or celsius > hi + DOMAIN_TOL:
                raise PropertyOutOfRangeError(value, self.valid_range[0], self.valid_range[1], param="温度")
            if celsius < lo:
                celsius = lo
            elif celsius > hi:
                celsius = hi
            return self._bound.eval_prop_scalar(prop_name, celsius)
        if is_scalar_real(T):
            _, celsius = self._celsius_scalar(T)
            return self._bound.eval_prop_scalar(prop_name, celsius)
        raw = _require_numpy().asarray(T)
        if raw.ndim == 0 and raw.dtype.kind in "iuf":
            _, celsius = self._celsius_scalar(float(raw))
            return self._bound.eval_prop_scalar(prop_name, celsius)
        celsius = self._celsius_array(T)
        if celsius.size == 0:
            return _require_numpy().empty(celsius.shape, dtype=float)
        np = _require_numpy()
        flat = np.ascontiguousarray(celsius, dtype=np.float64).reshape(-1)
        return self._bound.eval_prop_many(prop_name, flat).reshape(celsius.shape)

    def phase(self, T: Any) -> str | np.ndarray:
        """可用相态查询：``single_phase`` / ``phase_invalid`` / ``outside_domain``。

        判定统一按 ``valid_range``（模型域 ∩ 相界 ∩ 全部物性覆盖），与
        ``prop``/``state`` 的可接受温区严格一致。
        """
        if is_scalar_real(T):
            value = check_finite(require_scalar_real(T, param="温度"), param="温度")
            celsius = value - self._offset
            if celsius < self._domain_lo_c - DOMAIN_TOL or celsius > self._domain_hi_c + DOMAIN_TOL:
                return "outside_domain"
            if self._bound.valid_lo_c - DOMAIN_TOL <= celsius <= self._bound.valid_hi_c + DOMAIN_TOL:
                return "single_phase"
            return "phase_invalid"
        np = _require_numpy()
        raw = np.asarray(T)
        if raw.dtype.kind not in "iuf":
            raise InvalidInputError(f"温度必须是实数或实数数组，得到 {T!r}", value=T)
        arr = raw.astype(np.float64, copy=False)
        if arr.size and not bool(np.isfinite(arr).all()):
            raise InvalidInputError("温度必须是有限数值", value=T)
        if arr.ndim == 0:
            return self.phase(float(arr))
        celsius = arr - self._offset if self._offset else arr
        outside = (celsius < self._domain_lo_c - DOMAIN_TOL) | (celsius > self._domain_hi_c + DOMAIN_TOL)
        single = (celsius >= self._bound.valid_lo_c - DOMAIN_TOL) & (celsius <= self._bound.valid_hi_c + DOMAIN_TOL)
        return np.where(outside, "outside_domain", np.where(single, "single_phase", "phase_invalid"))

    def in_range(self, T: Any) -> bool | np.ndarray:
        """温度是否处于可用单相有效域（与 ``phase(T) == 'single_phase'`` 一致）。"""
        if is_scalar_real(T):
            value = check_finite(require_scalar_real(T, param="温度"), param="温度")
            celsius = value - self._offset
            return bool(self._bound.valid_lo_c - DOMAIN_TOL <= celsius <= self._bound.valid_hi_c + DOMAIN_TOL)
        np = _require_numpy()
        raw = np.asarray(T)
        if raw.dtype.kind not in "iuf":
            raise InvalidInputError(f"温度必须是实数或实数数组，得到 {T!r}", value=T)
        arr = raw.astype(np.float64, copy=False)
        if arr.size and not bool(np.isfinite(arr).all()):
            raise InvalidInputError("温度必须是有限数值", value=T)
        celsius = arr - self._offset if self._offset else arr
        return (celsius >= self._bound.valid_lo_c - DOMAIN_TOL) & (celsius <= self._bound.valid_hi_c + DOMAIN_TOL)

    # -- 统一状态查询 --------------------------------------------------------

    def state(
        self,
        T: Any = None,
        *,
        h: Any = None,
        s: Any = None,
    ) -> State:
        """按 ``T``、``h`` 或 ``s`` 之一返回单工况完整 ``State``。"""
        given = (T is not None) + (h is not None) + (s is not None)
        if given != 1:
            raise InvalidInputError("state() 需要且只能指定 T、h、s 三者之一")
        if T is not None:
            display_T, celsius = self._celsius_scalar(T)
        elif h is not None:
            celsius = self._solve_scalar("h", h)
            display_T = celsius + self._offset
        else:
            celsius = self._solve_scalar("s", s)
            display_T = celsius + self._offset
        rows = self._bound.eval_rows_scalar(celsius)
        return State(
            dataset=self.dataset,
            model_version=self.model_version,
            temp_unit=self.temp_unit,
            temperature=float(display_T),
            mass_fraction=self.mass_fraction,
            volume_fraction=self.volume_fraction,
            freezing=self.valid_range[0],
            boiling=self.valid_range[1],
            phase="single_phase",
            rho=float(rows[0]),
            cp=float(rows[1]),
            h=float(rows[2]),
            k=float(rows[3]),
            mu=float(rows[4]),
            s=float(rows[5]),
        )

    # -- 统一坐标反解 --------------------------------------------------------

    def _coord_bounds(self, coord: str) -> tuple[float, float]:
        bounds = self._coord_bounds_cache.get(coord)
        if bounds is None:
            v_lo = float(self._bound.eval_prop_scalar(coord, self._bound.valid_lo_c))
            v_hi = float(self._bound.eval_prop_scalar(coord, self._bound.valid_hi_c))
            if not (math.isfinite(v_lo) and math.isfinite(v_hi) and v_lo < v_hi):
                raise RuntimeDataError(f"{self.dataset} 的 {coord}(T) 在有效域内不是严格递增: {v_lo}, {v_hi}")
            bounds = (v_lo, v_hi)
            self._coord_bounds_cache[coord] = bounds
        return bounds

    def _coord_label_and_value(self, coord: str, value: Any) -> tuple[str, float]:
        label = "比焓 h" if coord == "h" else "比熵 s"
        number = check_finite(require_scalar_real(value, param=label), param=label)
        return label, number

    def _solve_scalar(self, coord: str, value: Any) -> float:
        label, target = self._coord_label_and_value(coord, value)
        v_lo, v_hi = self._coord_bounds(coord)
        tol = 1e-9 * max(1.0, abs(v_lo), abs(v_hi))
        if target < v_lo - tol or target > v_hi + tol:
            raise PropertyOutOfRangeError(target, v_lo, v_hi, param=label)
        if target <= v_lo:
            return self._bound.valid_lo_c
        if target >= v_hi:
            return self._bound.valid_hi_c

        lo = self._bound.valid_lo_c
        hi = self._bound.valid_hi_c
        last = self._last_T_by_coord.get(coord)
        if last is not None and lo <= last <= hi:
            t = last
        else:
            t = lo + (target - v_lo) / (v_hi - v_lo) * (hi - lo)
        bracket_lo = lo
        bracket_hi = hi
        bound = self._bound
        coord_props = ("h", "cp") if coord == "h" else ("s", "cp")
        kelvin = KELVIN_OFFSET
        for _ in range(_NEWTON_MAX_ITER):
            coord_value, cp = bound.eval_props_scalar(coord_props, t)
            residual = coord_value - target
            deriv = cp if coord == "h" else cp / (t + kelvin)
            if residual > 0.0:
                bracket_hi = t
            elif residual < 0.0:
                bracket_lo = t
            if deriv > 0.0 and math.isfinite(deriv):
                candidate = t - residual / deriv
            else:
                candidate = 0.5 * (bracket_lo + bracket_hi)
            if not (bracket_lo <= candidate <= bracket_hi):
                candidate = 0.5 * (bracket_lo + bracket_hi)
            delta = abs(candidate - t)
            t = candidate
            if delta <= _NEWTON_TOL or bracket_hi - bracket_lo <= _NEWTON_TOL:
                break
        else:
            raise RuntimeDataError(f"{label} 反解在 {_NEWTON_MAX_ITER} 次迭代内未收敛")
        self._last_T_by_coord[coord] = t
        return t

    def _solve_many(self, coord: str, values: Any) -> Any:
        np = _require_numpy()
        label = "比焓 h" if coord == "h" else "比熵 s"
        raw = np.asarray(values)
        if raw.dtype.kind not in "iuf":
            raise InvalidInputError(f"{label} 必须是实数或实数数组，得到 {values!r}", value=values)
        arr = raw.astype(np.float64, copy=False)
        if arr.ndim == 0:
            return self._solve_scalar(coord, float(arr)) + self._offset
        if arr.size == 0:
            return np.empty(arr.shape, dtype=np.float64)
        if not bool(np.isfinite(arr).all()):
            raise InvalidInputError(f"{label} 必须是有限数值", value=values)
        v_lo, v_hi = self._coord_bounds(coord)
        tol = 1e-9 * max(1.0, abs(v_lo), abs(v_hi))
        low = float(arr.min())
        high = float(arr.max())
        if low < v_lo - tol or high > v_hi + tol:
            outlier = low if low < v_lo - tol else high
            raise PropertyOutOfRangeError(outlier, v_lo, v_hi, param=label)
        shape = arr.shape
        flat = arr.reshape(-1)
        if low < v_lo or high > v_hi:
            flat = np.clip(flat, v_lo, v_hi)
        lo = self._bound.valid_lo_c
        hi = self._bound.valid_hi_c
        t_linear = lo + (flat - v_lo) / (v_hi - v_lo) * (hi - lo)
        t_out = t_linear.copy()
        active = (flat > v_lo) & (flat < v_hi)
        if bool(active.any()):
            targets = flat[active]
            t_act = t_linear[active]
            bracket_lo = np.full(t_act.shape, lo, dtype=np.float64)
            bracket_hi = np.full(t_act.shape, hi, dtype=np.float64)
            bound = self._bound
            kelvin = KELVIN_OFFSET
            coord_props = ("h", "cp") if coord == "h" else ("s", "cp")
            for _ in range(_NEWTON_MAX_ITER):
                rows = bound.eval_props_many(coord_props, t_act)
                residual = rows[0] - targets
                cp = rows[1]
                deriv = cp if coord == "h" else cp / (t_act + kelvin)
                pos = residual > 0.0
                neg = residual < 0.0
                bracket_hi = np.where(pos, t_act, bracket_hi)
                bracket_lo = np.where(neg, t_act, bracket_lo)
                with np.errstate(divide="ignore", invalid="ignore"):
                    candidate = t_act - residual / deriv
                midpoint = 0.5 * (bracket_lo + bracket_hi)
                bad = (~np.isfinite(candidate)) | (deriv <= 0.0) | (candidate < bracket_lo) | (candidate > bracket_hi)
                candidate = np.where(bad, midpoint, candidate)
                delta = np.abs(candidate - t_act)
                t_act = candidate
                if float(np.max(delta)) <= _NEWTON_TOL:
                    break
            else:
                raise RuntimeDataError(f"{label} 批量反解在 {_NEWTON_MAX_ITER} 次迭代内未收敛")
            t_out[active] = t_act
        result = t_out.reshape(shape)
        if self._offset:
            result = result + self._offset
        return result

    def temperature(self, *, h: Any = None, s: Any = None) -> float | np.ndarray:
        """由比焓 ``h`` 或比熵 ``s`` 反解温度（不返回完整状态）；支持标量与数组。"""
        if (h is None) == (s is None):
            raise InvalidInputError("temperature() 需要且只能指定 h 或 s 之一")
        if h is not None:
            if is_scalar_real(h):
                return self._solve_scalar("h", h) + self._offset
            return self._solve_many("h", h)
        if is_scalar_real(s):
            return self._solve_scalar("s", s) + self._offset
        return self._solve_many("s", s)

    def __repr__(self) -> str:
        return (
            f"Mixture(volume_fraction={self.volume_fraction!r}, "
            f"mass_fraction={self.mass_fraction!r}, dataset={self.dataset!r}, "
            f"temp_unit={self.temp_unit!r})"
        )


__all__ = ["Mixture"]
