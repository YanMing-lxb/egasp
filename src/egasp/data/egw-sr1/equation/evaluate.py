#!/usr/bin/env python3
"""EGW-SR1 表驱动求值器。

SR-1 没有拟合方程，只有冻结的 Dowtherm SR-1 表。本求值器读取同包的
``tables/runtime/egw_sr1_runtime.npz``，按质量分数入口做双线性查表，
不返回表外或相态无效的值。

``values`` 数组契约为 ``rho/mu/cp/k/h``；``s`` 存为独立数组，经
``evaluate("s", ...)`` 与 h 同一套相态/NaN 路径暴露。
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

VALUES_NAMES = ("rho", "mu", "cp", "k", "h")
# 对外可按名求值的物性：values 五物性 + 独立数组 s。
PROPERTY_NAMES = ("rho", "mu", "cp", "k", "h", "s")
DERIVED_NAMES = ("nu", "alpha", "pr")
_VOL_EPS = 1e-9
_VOL_SNAP = 1e-3
_HERE = Path(__file__).resolve().parent
_RUNTIME = _HERE.parent / "tables" / "runtime" / "egw_sr1_runtime.npz"
_MODEL = _HERE / "model.json"
_CACHE: dict[str, object] = {}


def load_model(path: str | Path | None = None) -> dict:
    return json.loads(Path(path or _MODEL).read_text(encoding="utf-8"))


def _data(path: str | Path | None = None) -> dict:
    npz = Path(path or _RUNTIME).resolve()
    key = str(npz)
    if _CACHE.get("path") != key:
        with np.load(npz) as d:
            _CACHE["data"] = {
                "vol_pct": np.asarray(d["vol_pct"], dtype=float),
                "T_C": np.asarray(d["T_C"], dtype=float),
                "property_names": [str(x) for x in d["property_names"]],
                "values": np.asarray(d["values"], dtype=float),
                "s": np.asarray(d["s"], dtype=float),
                "phase_status": np.asarray(d["phase_status"]),
            }
        _CACHE["path"] = key
    return _CACHE["data"]


def _vol_from_mass(w: float, model: dict | None = None) -> float:
    w = float(w)
    if not math.isfinite(w) or not (0.0 <= w <= 1.0):
        return float("nan")
    comp = (model or load_model()).get("composition", {})
    rho_w = float(comp["rho_w20_c"])
    rho_eg = float(comp["rho_eg20_c"])
    return 100.0 * w * rho_w / (rho_eg * (1.0 - w) + w * rho_w)


def _phase_limits(vol: float, model: dict | None = None) -> tuple[float, float]:
    surface = (model or load_model())["phase_surface"]
    v = np.asarray(surface["vol_pct"], dtype=float)
    f = np.asarray(surface["freezing_c"], dtype=float)
    b = np.asarray(surface["boiling_c"], dtype=float)
    return float(np.interp(vol, v, f)), float(np.interp(vol, v, b))


def _interp_array_at_vol(vol: float, arr: np.ndarray) -> np.ndarray:
    """按体积分数对 (21, 176) 数组做节点吸附/线性插值；返回 176 点温度序列。"""
    v = _data()["vol_pct"]
    if vol < v[0] - _VOL_EPS or vol > v[-1] + _VOL_EPS:
        raise ValueError(f"volume fraction {vol} outside [{v[0]}, {v[-1]}]")
    vol = float(np.clip(vol, v[0], v[-1]))
    i1 = int(np.searchsorted(v, vol, side="left"))
    i1 = min(max(i1, 1), len(v) - 1)
    i0 = i1 - 1
    # 质量分数↔体积分数往返（含 6 位小数舍入）会带来 ulp 级误差；
    # 落在节点 1e-3 vol% 内直接吸附，否则 10/90 vol% 端点会跨进相邻空列
    # （5 或 95 vol% 全 NaN），整行被 NaN 污染。
    if abs(vol - v[i0]) <= _VOL_SNAP:
        return arr[i0].copy()
    if abs(vol - v[i1]) <= _VOL_SNAP:
        return arr[i1].copy()
    f = (vol - v[i0]) / (v[i1] - v[i0])
    return (1.0 - f) * arr[i0] + f * arr[i1]


def _column(prop: str) -> np.ndarray:
    data = _data()
    if prop == "s":
        return data["s"]
    names = data["property_names"]
    if prop not in names:
        raise KeyError(f"unknown property {prop!r}; expected {list(PROPERTY_NAMES)}")
    return data["values"][:, names.index(prop), :]


def evaluate(prop: str, w: float, T_C: float, model: dict | None = None) -> float:
    """按质量分数 ``w`` 与摄氏度 ``T_C`` 查表；表外（温度或浓度）返回 NaN，不钳制。"""
    model = model or load_model()
    vol = _vol_from_mass(float(w), model)
    if not np.isfinite(vol) or not (0.0 <= vol <= 100.0):
        return float("nan")
    t = float(T_C)
    t_grid = _data()["T_C"]
    if not np.isfinite(t) or t < float(t_grid[0]) or t > float(t_grid[-1]):
        return float("nan")
    y = _interp_array_at_vol(vol, _column(prop))
    return float(np.interp(t, t_grid, y))


def evaluate_all(w: float, T_C: float, model: dict | None = None) -> dict[str, float]:
    """返回五物性 + s；派生量按同一表计算。"""
    values = {name: evaluate(name, w, T_C, model) for name in PROPERTY_NAMES}
    rho, mu, cp, k = values["rho"], values["mu"], values["cp"], values["k"]
    if min(rho, cp, k) > 0 and np.isfinite(mu):
        values["nu"] = mu / rho
        values["alpha"] = k / (rho * cp)
        values["pr"] = mu * cp / k
    else:
        values.update({"nu": float("nan"), "alpha": float("nan"), "pr": float("nan")})
    return values


def evaluate_checked(prop: str, w: float, T_C: float, model: dict | None = None) -> float:
    """相态有效时返回物性；否则抛出 ValueError。"""
    model = model or load_model()
    w_f, t_f = float(w), float(T_C)
    if not math.isfinite(w_f) or not (0.0 <= w_f <= 1.0):
        raise ValueError(f"mass fraction out of [0,1]: {w!r}")
    if not math.isfinite(t_f):
        raise ValueError(f"temperature must be finite: {T_C!r}")
    vol = _vol_from_mass(w_f, model)
    freezing, boiling = _phase_limits(vol, model)
    if not (freezing <= t_f <= boiling):
        raise ValueError(f"phase_invalid at {T_C} C, vol={vol:.3f}% (freezing={freezing}, boiling={boiling})")
    value = evaluate(prop, w, T_C, model)
    if not np.isfinite(value):
        raise ValueError(f"{prop} has no data at {T_C} C, vol={vol:.3f}%")
    return value


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description="EGW-SR1 表驱动求值器")
    p.add_argument("--list", action="store_true", help="列出物性名")
    p.add_argument("--prop", default="rho")
    p.add_argument("--mass", type=float, default=0.5)
    p.add_argument("--temp", type=float, default=25.0)
    args = p.parse_args()
    if args.list:
        print("\n".join(PROPERTY_NAMES + DERIVED_NAMES))
    else:
        print(evaluate(args.prop, args.mass, args.temp))
