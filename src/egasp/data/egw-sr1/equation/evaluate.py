#!/usr/bin/env python3
"""EGW-SR1 系数模型求值器（仅标准库）。

SR-1 的 rho / mu / cp / k / h / s 均以 Chebyshev 张量系数存储在同目录
``model.json`` 中，本求值器按质量分数入口求值，不做插值查表。
未覆盖的浓度/温度区间（由 model.json 的 coverage 逐物性边界给出）与相态
无效区返回 NaN（``evaluate``）或抛出 ValueError（``evaluate_checked``），
不钳制、不外推。

``h`` / ``s`` 为相对环境基准 T0=25 °C 的总焓/总熵（J/kg、J/(kg·K)）；
``nu`` / ``alpha`` / ``pr`` 由 rho / mu / cp / k 派生。
"""

from __future__ import annotations

import json
import math
from pathlib import Path

PROPERTY_NAMES = ("rho", "mu", "cp", "k", "h", "s")
CORE_NAMES = ("rho", "mu", "cp", "k")
DERIVED_NAMES = ("nu", "alpha", "pr")
_DERIVED_BASE = ("nu", "alpha", "pr")
PROPERTIES = PROPERTY_NAMES + DERIVED_NAMES
UNITS = {
    "rho": "kg/m3",
    "mu": "Pa*s",
    "cp": "J/(kg*K)",
    "k": "W/(m*K)",
    "h": "J/kg (total enthalpy, T0=25 C reference)",
    "s": "J/(kg*K) (total entropy, T0=25 C reference)",
    "nu": "m2/s",
    "alpha": "m2/s",
    "pr": "-",
}
_VOL_EPS = 1e-9
_VOL_SNAP = 1e-3
_HERE = Path(__file__).resolve().parent
_MODEL = _HERE / "model.json"
_CACHE: dict[str, object] = {}


def load_model(path: str | Path | None = None) -> dict:
    target = Path(path) if path is not None else _MODEL
    key = str(target.resolve())
    cached = _CACHE.get("model")
    if isinstance(cached, dict) and _CACHE.get("path") == key:
        return cached  # type: ignore[return-value]
    model = json.loads(target.read_text(encoding="utf-8"))
    _CACHE.update({"path": key, "model": model})
    return model


def cheb_t(x: float, n: int) -> list[float]:
    out = [1.0]
    if n == 0:
        return out
    out.append(x)
    for _i in range(2, n + 1):
        out.append(2.0 * x * out[-1] - out[-2])
    return out


def cheb_tensor(coef: list[float], dw: int, dt: int, w: float, t_c: float) -> float:
    tx = cheb_t(2.0 * w - 1.0, dw)
    ty = cheb_t(2.0 * (t_c + 50.0) / 175.0 - 1.0, dt)
    total = 0.0
    index = 0
    for i in range(dw + 1):
        for j in range(dt + 1):
            total += coef[index] * tx[i] * ty[j]
            index += 1
    if index != len(coef):
        raise ValueError(f"coefficient count {len(coef)} != {index}")
    return total


def _eval_spec(spec: dict, w: float, t_c: float) -> float:
    kind = spec.get("kind")
    raw = cheb_tensor(
        spec["coefficients"],
        int(spec["degree_w"]),
        int(spec["degree_t"]),
        w,
        t_c,
    )
    if kind == "cheb_linear":
        return raw
    if kind == "cheb_log":
        return math.exp(raw)
    raise ValueError(f"unsupported property kind: {kind!r}")


def _vol_from_mass(w: float, model: dict) -> float:
    w = float(w)
    if not math.isfinite(w) or not (0.0 <= w <= 1.0):
        return float("nan")
    comp = model["composition"]
    rho_w = float(comp["rho_w20_c"])
    rho_eg = float(comp["rho_eg20_c"])
    return 100.0 * w * rho_w / (rho_eg * (1.0 - w) + w * rho_w)


def _interp_nan(x: float, xs: list[float], ys: list[float]) -> float:
    """线性插值；越界端点无外推，锚点为 None/NaN 时返回 NaN。"""
    if not math.isfinite(x) or x < xs[0] - _VOL_EPS or x > xs[-1] + _VOL_EPS:
        return float("nan")
    x = min(max(x, xs[0]), xs[-1])
    for i in range(len(xs)):
        if abs(x - xs[i]) <= 1e-12:
            return float(ys[i]) if ys[i] is not None else float("nan")
    for i in range(1, len(xs)):
        if x < xs[i]:
            y0, y1 = ys[i - 1], ys[i]
            if y0 is None or y1 is None:
                return float("nan")
            f = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            return float(y0) + f * (float(y1) - float(y0))
    return float("nan")


def _snap_index(vol: float, xs: list[float]) -> tuple[int | None, int | None, float]:
    """返回 (左节点, 右节点, 分数)；落在节点 1e-3 内返回 (i, None, 0)。"""
    if vol < xs[0] - _VOL_EPS or vol > xs[-1] + _VOL_EPS:
        return None, None, float("nan")
    vol = min(max(vol, xs[0]), xs[-1])
    i1 = max(1, min(len(xs) - 1, _left_index(xs, vol)))
    i0 = i1 - 1
    if abs(vol - xs[i0]) <= _VOL_SNAP:
        return i0, None, 0.0
    if abs(vol - xs[i1]) <= _VOL_SNAP:
        return i1, None, 0.0
    return i0, i1, (vol - xs[i0]) / (xs[i1] - xs[i0])


def _left_index(xs: list[float], vol: float) -> int:
    lo, hi = 0, len(xs)
    while lo < hi:
        mid = (lo + hi) // 2
        if xs[mid] < vol:
            lo = mid + 1
        else:
            hi = mid
    return lo


def _phase_limits(vol: float, model: dict) -> tuple[float, float]:
    surface = model["phase_surface"]
    v = [float(x) for x in surface["vol_pct"]]
    f = surface["freezing_c"]
    b = surface["boiling_c"]
    return _interp_nan(vol, v, f), _interp_nan(vol, v, b)


def _coverage_limits(prop: str, vol: float, model: dict) -> tuple[float, float]:
    coverage = model["coverage"]
    v = [float(x) for x in coverage["vol_pct"]]
    item = coverage["properties"][prop]
    lo = item["lower_c"]
    hi = item["upper_c"]
    i0, i1, _f = _snap_index(vol, v)
    if i0 is None:
        return float("nan"), float("nan")
    if i1 is None:
        return (
            float(lo[i0]) if lo[i0] is not None else float("nan"),
            float(hi[i0]) if hi[i0] is not None else float("nan"),
        )
    vals = [lo[i0], lo[i1], hi[i0], hi[i1]]
    if any(x is None for x in vals):
        return float("nan"), float("nan")
    # 中间体积分数要求两个相邻节点在同一温度都有数据（与双线性/保守掩码口径一致）。
    return max(float(lo[i0]), float(lo[i1])), min(float(hi[i0]), float(hi[i1]))


def _require_property(prop: str) -> None:
    if prop not in PROPERTIES:
        raise KeyError(f"unknown property {prop!r}; expected {list(PROPERTIES)}")


def _derive_numeric(values: dict[str, float]) -> tuple[float, float, float]:
    rho, mu, cp, k = values["rho"], values["mu"], values["cp"], values["k"]
    if (
        all(math.isfinite(x) and x > 0 for x in (rho, cp, k))
        and math.isfinite(mu)
    ):
        return mu / rho, k / (rho * cp), cp * mu / k
    return float("nan"), float("nan"), float("nan")


def _evaluate_basic(prop: str, w_f: float, t_f: float, model: dict) -> float:
    if not (math.isfinite(w_f) and math.isfinite(t_f)):
        return float("nan")
    vol = _vol_from_mass(w_f, model)
    if not (math.isfinite(vol) and 0.0 <= vol <= 100.0):
        return float("nan")
    if not (-50.0 <= t_f <= 125.0):
        return float("nan")
    freezing, boiling = _phase_limits(vol, model)
    if not (math.isfinite(freezing) and math.isfinite(boiling)):
        return float("nan")
    if t_f < freezing - 1e-9 or t_f > boiling + 1e-9:
        return float("nan")
    lo, hi = _coverage_limits(prop, vol, model)
    if not (math.isfinite(lo) and math.isfinite(hi)):
        return float("nan")
    if t_f < lo - 1e-9 or t_f > hi + 1e-9:
        return float("nan")
    return float(_eval_spec(model["properties"][prop], w_f, t_f))


def evaluate(prop: str, w: float, T_C: float, model: dict | None = None) -> float:
    """按质量分数 ``w`` 与摄氏度 ``T_C`` 求值；覆盖外/相态无效返回 NaN，不外推。"""
    model = model or load_model()
    _require_property(prop)
    w_f = float(w)
    t_f = float(T_C)
    if prop in _DERIVED_BASE:
        values = {
            name: _evaluate_basic(name, w_f, t_f, model) for name in CORE_NAMES
        }
        derived = _derive_numeric(values)
        return float(derived[_DERIVED_BASE.index(prop)])
    return _evaluate_basic(prop, w_f, t_f, model)


def evaluate_all(
    w: float, T_C: float, model: dict | None = None
) -> dict[str, float]:
    """一次返回 rho/mu/cp/k/h/s 与派生量；无效工况对应项为 NaN。"""
    model = model or load_model()
    w_f = float(w)
    t_f = float(T_C)
    values = {
        name: _evaluate_basic(name, w_f, t_f, model) for name in PROPERTY_NAMES
    }
    nu, alpha, pr = _derive_numeric(values)
    values["nu"] = nu
    values["alpha"] = alpha
    values["pr"] = pr
    return values


def evaluate_checked(
    prop: str, w: float, T_C: float, model: dict | None = None
) -> float:
    """相态与覆盖有效时返回物性；否则抛出 ValueError。"""
    model = model or load_model()
    _require_property(prop)
    w_f, t_f = float(w), float(T_C)
    if not math.isfinite(w_f) or not (0.0 <= w_f <= 1.0):
        raise ValueError(f"mass fraction out of [0,1]: {w!r}")
    if not math.isfinite(t_f):
        raise ValueError(f"temperature must be finite: {T_C!r}")
    vol = _vol_from_mass(w_f, model)
    freezing, boiling = _phase_limits(vol, model)
    if not (
        math.isfinite(freezing)
        and math.isfinite(boiling)
        and freezing - 1e-9 <= t_f <= boiling + 1e-9
    ):
        raise ValueError(
            f"phase_invalid at {T_C} C, vol={vol:.3f}% "
            f"(freezing={freezing}, boiling={boiling})"
        )
    value = evaluate(prop, w_f, t_f, model)
    if not math.isfinite(value):
        raise ValueError(f"{prop} has no data at {T_C} C, vol={vol:.3f}%")
    return value


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="EGW-SR1 系数模型求值器")
    parser.add_argument("--list", action="store_true", help="列出物性名与单位")
    parser.add_argument("--prop", default="rho")
    parser.add_argument("--mass", type=float, default=0.5)
    parser.add_argument("--temp", type=float, default=25.0)
    args = parser.parse_args()
    if args.list:
        for name in PROPERTIES:
            print(f"{name:8s} {UNITS[name]}")
    else:
        print(evaluate(args.prop, args.mass, args.temp))
