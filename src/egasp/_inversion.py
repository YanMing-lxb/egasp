"""T(h) / T(s) 统一坐标反解：惰性单调锚点 + 区间定位 + safeguarded Newton。

反解只使用现有 ``h(T)`` / ``s(T)`` 曲面与 ``cp`` 曲面作为唯一权威，不修改
数据包、不引入新的拟合系数。锚点表惰性构建并缓存：包含单调坐标值、端点位
置与三次 Hermite 初值系数；之后按区间定位并执行带区间保护的 Newton 精修。
标量路径保持纯 Python；数组路径按需使用 numpy，单点数组直接复用标量核心。
"""

from __future__ import annotations

import math
from bisect import bisect_right
from typing import Any

from egasp._properties import KELVIN_OFFSET
from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError, RuntimeDataError
from egasp.validate import check_finite, require_scalar_real

_NEWTON_TOL = 1e-10
_NEWTON_MAX_ITER = 60
_ANCHOR_COUNT = 49
_ANCHOR_WARMUP = 2


def _require_numpy() -> Any:
    from egasp._model import _require_numpy

    return _require_numpy()


class _AnchorTable:
    """单坐标的单调锚点表，预计算逐区间三次 Hermite 系数。"""

    __slots__ = (
        "c1",
        "c1_s",
        "c2",
        "c2_s",
        "c3",
        "c3_s",
        "inv_dh",
        "inv_dh_s",
        "is_numpy",
        "temps",
        "temps_s",
        "values",
        "values_s",
    )

    def __init__(self, temps: Any, values: Any, slopes: Any, *, is_numpy: bool) -> None:
        if is_numpy:
            dt = temps[1:] - temps[:-1]
            dh = values[1:] - values[:-1]
            m0 = dh / slopes[:-1]
            m1 = dh / slopes[1:]
            self.inv_dh = 1.0 / dh
            self.c1 = m0
            self.c2 = 3.0 * dt - 2.0 * m0 - m1
            self.c3 = m0 + m1 - 2.0 * dt
            self.temps_s = temps.tolist()
            self.values_s = values.tolist()
            self.inv_dh_s = self.inv_dh.tolist()
            self.c1_s = self.c1.tolist()
            self.c2_s = self.c2.tolist()
            self.c3_s = self.c3.tolist()
        else:
            count = len(temps) - 1
            inv_dh: list[float] = []
            c1: list[float] = []
            c2: list[float] = []
            c3: list[float] = []
            for index in range(count):
                dt = temps[index + 1] - temps[index]
                dh = values[index + 1] - values[index]
                m0 = dh / slopes[index]
                m1 = dh / slopes[index + 1]
                inv_dh.append(1.0 / dh)
                c1.append(m0)
                c2.append(3.0 * dt - 2.0 * m0 - m1)
                c3.append(m0 + m1 - 2.0 * dt)
            self.inv_dh = tuple(inv_dh)
            self.c1 = tuple(c1)
            self.c2 = tuple(c2)
            self.c3 = tuple(c3)
            self.temps_s = temps
            self.values_s = values
            self.inv_dh_s = self.inv_dh
            self.c1_s = self.c1
            self.c2_s = self.c2
            self.c3_s = self.c3
        self.temps = temps
        self.values = values
        self.is_numpy = is_numpy


class InversionSolver:
    """每个 ``Mixture`` 独享的反解缓存与算法实现。"""

    __slots__ = ("_anchor_cache", "_bounds_cache", "_bound", "_dataset", "_last_t", "_scalar_calls")

    def __init__(self, bound: Any, dataset: str = "tp5") -> None:
        self._bound = bound
        self._dataset = dataset
        self._bounds_cache: dict[str, tuple[float, float]] = {}
        self._anchor_cache: dict[str, _AnchorTable | bool] = {}
        self._last_t: dict[str, float] = {}
        self._scalar_calls: dict[str, int] = {}

    @staticmethod
    def _label(coord: str) -> str:
        return "比焓 h" if coord == "h" else "比熵 s"

    def _bounds(self, coord: str) -> tuple[float, float]:
        bounds = self._bounds_cache.get(coord)
        if bounds is None:
            lo = self._bound.valid_lo_c
            hi = self._bound.valid_hi_c
            v_lo = float(self._bound.eval_prop_scalar(coord, lo))
            v_hi = float(self._bound.eval_prop_scalar(coord, hi))
            if not (math.isfinite(v_lo) and math.isfinite(v_hi) and v_lo < v_hi):
                raise RuntimeDataError(f"{self._dataset} 的 {coord}(T) 在有效域内不是严格递增: {v_lo}, {v_hi}")
            bounds = (v_lo, v_hi)
            self._bounds_cache[coord] = bounds
        return bounds

    def _build_anchors_scalar(self, coord: str, lo: float, hi: float, v_lo: float, v_hi: float) -> _AnchorTable | bool:
        count = _ANCHOR_COUNT
        span = hi - lo
        kelvin = KELVIN_OFFSET
        coord_props = ("h", "cp") if coord == "h" else ("s", "cp")
        eval_props = self._bound.eval_props_scalar
        temps = [lo + span * index / (count - 1) for index in range(count)]
        values = [v_lo]
        slopes: list[float] = []
        for index, t_c in enumerate(temps):
            coord_value, cp = eval_props(coord_props, t_c)
            if not (math.isfinite(coord_value) and math.isfinite(cp) and cp > 0.0):
                return False
            slope = cp if coord == "h" else cp / (t_c + kelvin)
            if not (math.isfinite(slope) and slope > 0.0):
                return False
            slopes.append(slope)
            if index == 0 or index == count - 1:
                continue
            if not (coord_value > values[-1]):
                return False
            values.append(float(coord_value))
        if not (v_hi > values[-1]):
            return False
        values.append(v_hi)
        return _AnchorTable(tuple(temps), tuple(values), tuple(slopes), is_numpy=False)

    def _build_anchors_array(self, coord: str, lo: float, hi: float, v_lo: float, v_hi: float) -> _AnchorTable | bool:
        np = _require_numpy()
        temps = np.linspace(lo, hi, _ANCHOR_COUNT)
        coord_props = ("h", "cp") if coord == "h" else ("s", "cp")
        rows = self._bound.eval_props_many(coord_props, temps)
        values = np.asarray(rows[0], dtype=np.float64).copy()
        cp = np.asarray(rows[1], dtype=np.float64)
        if values.shape != temps.shape or not bool(np.isfinite(values).all()) or not bool(np.isfinite(cp).all()):
            return False
        slopes = cp if coord == "h" else cp / (temps + KELVIN_OFFSET)
        if not bool(np.all(slopes > 0.0)):
            return False
        values[0] = v_lo
        values[-1] = v_hi
        if not bool(np.all(values[1:] > values[:-1])):
            return False
        return _AnchorTable(temps, values, np.asarray(slopes, dtype=np.float64), is_numpy=True)

    def _anchors_scalar(self, coord: str) -> _AnchorTable | None:
        if coord in self._anchor_cache:
            cached = self._anchor_cache[coord]
            return cached if isinstance(cached, _AnchorTable) else None
        calls = self._scalar_calls.get(coord, 0) + 1
        self._scalar_calls[coord] = calls
        if calls < _ANCHOR_WARMUP:
            return None
        lo = self._bound.valid_lo_c
        hi = self._bound.valid_hi_c
        v_lo, v_hi = self._bounds(coord)
        built = self._build_anchors_scalar(coord, lo, hi, v_lo, v_hi)
        self._anchor_cache[coord] = built
        return built if isinstance(built, _AnchorTable) else None

    def _anchors_array(self, coord: str) -> _AnchorTable | None:
        cached = self._anchor_cache.get(coord)
        if isinstance(cached, _AnchorTable):
            return cached if cached.is_numpy else self._promote_anchors(coord, cached)
        if cached is False:
            return None
        lo = self._bound.valid_lo_c
        hi = self._bound.valid_hi_c
        v_lo, v_hi = self._bounds(coord)
        built = self._build_anchors_array(coord, lo, hi, v_lo, v_hi)
        self._anchor_cache[coord] = built
        return built if isinstance(built, _AnchorTable) else None

    def _promote_anchors(self, coord: str, table: _AnchorTable) -> _AnchorTable:
        np = _require_numpy()
        temps = np.asarray(table.temps, dtype=np.float64)
        values = np.asarray(table.values, dtype=np.float64)
        # 由预计算的区间多项式反推端点斜率并非必要：直接重建锚点表更稳妥。
        lo = float(temps[0])
        hi = float(temps[-1])
        v_lo = float(values[0])
        v_hi = float(values[-1])
        built = self._build_anchors_array(coord, lo, hi, v_lo, v_hi)
        self._anchor_cache[coord] = built
        return built if isinstance(built, _AnchorTable) else None

    def solve_scalar(self, coord: str, value: Any) -> float:
        """标量 h/s → 摄氏温度；返回 °C（由调用方换算显示单位）。"""
        label = self._label(coord)
        target = check_finite(require_scalar_real(value, param=label), param=label)
        v_lo, v_hi = self._bounds(coord)
        tol = 1e-9 * max(1.0, abs(v_lo), abs(v_hi))
        if target < v_lo - tol or target > v_hi + tol:
            raise PropertyOutOfRangeError(target, v_lo, v_hi, param=label)
        lo = self._bound.valid_lo_c
        hi = self._bound.valid_hi_c
        if target <= v_lo:
            return lo
        if target >= v_hi:
            return hi

        table = self._anchors_scalar(coord)
        if table is not None:
            values = table.values_s
            temps = table.temps_s
            inv_dh = table.inv_dh_s
            c1 = table.c1_s
            c2 = table.c2_s
            c3 = table.c3_s
            index = bisect_right(values, target) - 1
            if index < 0:
                index = 0
            elif index >= len(temps) - 1:
                index = len(temps) - 2
            s = (target - values[index]) * inv_dh[index]
            t = temps[index] + s * (c1[index] + s * (c2[index] + s * c3[index]))
            bracket_lo = temps[index]
            bracket_hi = temps[index + 1]
            if t < bracket_lo:
                t = bracket_lo
            elif t > bracket_hi:
                t = bracket_hi
        else:
            last = self._last_t.get(coord)
            if last is not None and lo <= last <= hi:
                t = last
            else:
                t = lo + (target - v_lo) / (v_hi - v_lo) * (hi - lo)
            bracket_lo = lo
            bracket_hi = hi

        bound = self._bound
        coord_props = ("h", "cp") if coord == "h" else ("s", "cp")
        kelvin = KELVIN_OFFSET
        eval_props = bound.eval_props_scalar
        for _ in range(_NEWTON_MAX_ITER):
            coord_value, cp = eval_props(coord_props, t)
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
        self._last_t[coord] = t
        return t

    def solve_array(self, coord: str, values: Any) -> float | Any:
        """数组 h/s → 摄氏温度数组；保持输入形状，0 维数组返回标量。"""
        np = _require_numpy()
        label = self._label(coord)
        raw = np.asarray(values)
        if raw.dtype.kind not in "iuf":
            raise InvalidInputError(f"{label} 必须是实数或实数数组，得到 {values!r}", value=values)
        arr = raw.astype(np.float64, copy=False)
        if arr.ndim == 0:
            return self.solve_scalar(coord, float(arr))
        if arr.size == 0:
            return np.empty(arr.shape, dtype=np.float64)
        if arr.size == 1:
            scalar = self.solve_scalar(coord, float(arr.reshape(-1)[0]))
            return np.full(arr.shape, scalar, dtype=np.float64)
        if not bool(np.isfinite(arr).all()):
            raise InvalidInputError(f"{label} 必须是有限数值", value=values)
        v_lo, v_hi = self._bounds(coord)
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
        t_out = np.empty(flat.shape, dtype=np.float64)
        active_mask = (flat > v_lo) & (flat < v_hi)
        t_out[flat <= v_lo] = lo
        t_out[flat >= v_hi] = hi
        if bool(active_mask.any()):
            targets = flat[active_mask]
            table = self._anchors_array(coord)
            if table is not None:
                temps = table.temps
                anchor_values = table.values
                index = np.searchsorted(anchor_values, targets, side="right") - 1
                s = (targets - anchor_values[index]) * table.inv_dh[index]
                c1 = table.c1[index]
                c2 = table.c2[index]
                c3 = table.c3[index]
                bracket_lo = temps[index]
                bracket_hi = temps[index + 1]
                t_act = bracket_lo + s * (c1 + s * (c2 + s * c3))
                np.clip(t_act, bracket_lo, bracket_hi, out=t_act)
            else:
                t_act = lo + (targets - v_lo) / (v_hi - v_lo) * (hi - lo)
                bracket_lo = np.full(targets.shape, lo, dtype=np.float64)
                bracket_hi = np.full(targets.shape, hi, dtype=np.float64)

            bound = self._bound
            coord_props = ("h", "cp") if coord == "h" else ("s", "cp")
            kelvin = KELVIN_OFFSET
            eval_props = bound.eval_props_many
            with np.errstate(divide="ignore", invalid="ignore"):
                for _ in range(_NEWTON_MAX_ITER):
                    rows = eval_props(coord_props, t_act)
                    residual = rows[0] - targets
                    cp = rows[1]
                    deriv = cp if coord == "h" else cp / (t_act + kelvin)
                    candidate = t_act - residual / deriv
                    step = candidate - t_act
                    if float(np.abs(step).max()) <= _NEWTON_TOL:
                        # 本轮步长已小于阈值：先落点再结束，无需再更新区间。
                        t_act = candidate
                        break
                    np.copyto(bracket_hi, t_act, where=residual > 0.0)
                    np.copyto(bracket_lo, t_act, where=residual < 0.0)
                    bad = (candidate < bracket_lo) | (candidate > bracket_hi) | ~np.isfinite(step)
                    if bool(bad.any()):
                        midpoint = 0.5 * (bracket_lo + bracket_hi)
                        np.copyto(candidate, midpoint, where=bad)
                    t_act = candidate
                else:
                    raise RuntimeDataError(f"{label} 批量反解在 {_NEWTON_MAX_ITER} 次迭代内未收敛")
            t_out[active_mask] = t_act
            self._last_t[coord] = float(t_act[0])
        return t_out.reshape(shape)


__all__ = ["InversionSolver"]
