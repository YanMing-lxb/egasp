#!/usr/bin/env python3
"""EGW-SR1 运行时表读取器（按物性名取数，禁止硬编码位置索引）。

用法：
    from runtime_reader import RuntimeTable
    rt = RuntimeTable("egw_sr1_runtime.npz")
    rho = rt.property("rho")          # (21, 176)
    point = rt.at(10, 75)             # 50 vol%, 25 °C
    many = rt.at_many(10, np.array([0.0, 25.0, 80.0]))

约定：
- `vol_pct` 是 20 °C 体积分数，表索引；
- 方程入口用质量分数 `w = mass_pct / 100`；
- 固定浓度热路径用 `values[i, :, j]`，切片 C 连续；
- 浓度落在 1e-3 vol% 节点内吸附到单行；区间单边相态无效保守返回 NaN；
- `quality_envelope()` 现算 min_c/max_c，不落盘、不叫 range。
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

QUALITY = {"supported": 0, "limited": 1, "extrapolated": 2, "no_data": 3, "not_applicable": 4}
_VOL_SNAP = 1e-3
_T_SNAP = 1e-12

# 理想混合熵参数（与 metadata.thermo_basis.composition 一致）。
_M_W = 18.0153
_M_EG = 62.068
_R = 8.314462618


def _maybe(data: np.lib.npyio.NpzFile, name: str) -> np.ndarray | None:
    return np.asarray(data[name], dtype=float) if name in data.files else None


class RuntimeTable:
    def __init__(self, npz_path: str | Path, metadata_path: str | Path | None = None):
        self.path = Path(npz_path)
        with np.load(self.path) as data:
            self.vol_pct = np.asarray(data["vol_pct"], dtype=float)
            self.mass_pct = np.asarray(data["mass_pct"], dtype=float)
            self.T_C = np.asarray(data["T_C"], dtype=float)
            self.T_K = np.asarray(data["T_K"], dtype=float)
            self.property_names = [str(x) for x in data["property_names"]]
            self.values = np.asarray(data["values"], dtype=float)
            self.phase_status = np.asarray(data["phase_status"])
            self.property_valid = np.asarray(data["property_valid"], dtype=bool)
            self.quality_class = np.asarray(data["quality_class"])
            self.s = np.asarray(data["s"], dtype=float)
            self.thermo_valid = np.asarray(data["thermo_valid"], dtype=bool)
            self.thermo_quality_class = np.asarray(data["thermo_quality_class"])
            self.baseline_h0 = _maybe(data, "baseline_h0")
            self.baseline_s0 = _maybe(data, "baseline_s0")
            self.excess_hE = _maybe(data, "excess_hE")
            self.excess_sE = _maybe(data, "excess_sE")
            self.excess_valid = np.asarray(data["excess_valid"], dtype=bool) if "excess_valid" in data.files else None
        self._index = {name: i for i, name in enumerate(self.property_names)}
        self.metadata = {}
        meta_path = Path(metadata_path) if metadata_path else self.path.with_name("egw_sr1_metadata.json")
        if meta_path.exists():
            self.metadata = json.loads(meta_path.read_text(encoding="utf-8"))
        self._t0 = float(self.T_C[0])
        self._dt = float(self.T_C[1] - self.T_C[0])
        comp = self.metadata.get("composition", {})
        self.rho_w20 = float(comp.get("rho_w20_c", 0.0))
        self.rho_eg20 = float(comp.get("rho_eg20_c", 0.0))

    def _prop_index(self, name: str) -> int:
        try:
            return self._index[name]
        except KeyError as exc:
            raise KeyError(f"unknown property {name!r}; available {self.property_names}") from exc

    def _vol_bracket(self, vol_pct: float) -> tuple[int, int, float]:
        """返回相邻节点 (i0, i1) 与线性权重；节点 1e-3 vol% 内吸附到单行。"""
        v = float(vol_pct)
        if not np.isfinite(v) or v < float(self.vol_pct[0]) or v > float(self.vol_pct[-1]):
            raise ValueError(f"vol_pct {v} outside [{self.vol_pct[0]}, {self.vol_pct[-1]}]")
        i1 = int(np.searchsorted(self.vol_pct, v, side="left"))
        i1 = min(max(i1, 1), len(self.vol_pct) - 1)
        i0 = i1 - 1
        if abs(v - float(self.vol_pct[i0])) <= _VOL_SNAP:
            return i0, i0, 0.0
        if abs(v - float(self.vol_pct[i1])) <= _VOL_SNAP:
            return i1, i1, 0.0
        f = (v - float(self.vol_pct[i0])) / (float(self.vol_pct[i1]) - float(self.vol_pct[i0]))
        return i0, i1, float(f)

    def _t_bracket(self, t_c: float) -> tuple[int, int, float]:
        """返回相邻温度节点与权重；精确节点吸附，避免 0 * NaN。"""
        pos = (float(t_c) - self._t0) / self._dt
        j0 = int(np.floor(pos))
        j0 = int(np.clip(j0, 0, len(self.T_C) - 2))
        frac = float(pos - j0)
        if abs(frac) <= _T_SNAP:
            return j0, j0, 0.0
        if abs(frac - 1.0) <= _T_SNAP:
            return j0 + 1, j0 + 1, 0.0
        return j0, j0 + 1, frac

    @staticmethod
    def _blend(y0: float, y1: float, frac: float) -> float:
        """零权重时直接返回端点值，避免 ``0 * NaN``。"""
        if frac == 0.0:
            return float(y0)
        if frac == 1.0:
            return float(y1)
        return float(y0 + frac * (y1 - y0))

    def property(self, name: str) -> np.ndarray:
        """按名返回 (21, 176) 物性表；调用方不得再用 0..4 位置猜物性。"""
        if name == "s":
            return self.s
        return self.values[:, self._prop_index(name), :]

    def mass_fraction(self, vol_pct: float) -> float:
        """体积分数（0–100 vol%）→ 质量分数（0–1），用 metadata 端点密度。"""
        if self.rho_w20 > 0 and self.rho_eg20 > 0:
            phi = float(vol_pct) / 100.0
            return float(phi * self.rho_eg20 / (phi * self.rho_eg20 + (1.0 - phi) * self.rho_w20))
        return float(np.interp(vol_pct, self.vol_pct, self.mass_pct)) / 100.0

    def volume_fraction(self, mass: float) -> float:
        """质量分数（0–1）→ 体积分数（0–100 vol%），用 metadata 端点密度。"""
        if self.rho_w20 > 0 and self.rho_eg20 > 0:
            return float(100.0 * mass * self.rho_w20 / (self.rho_eg20 * (1.0 - mass) + mass * self.rho_w20))
        return float(np.interp(mass * 100.0, self.mass_pct, self.vol_pct))

    @staticmethod
    def ideal_mixing_entropy(mass_fraction: float) -> float:
        """理想混合熵 s_mix^id [J/(kg·K)]，由 EG 质量分数 w 公式直算。

        n_tot = 1000*(w/M_eg + (1-w)/M_w)；
        s_mix^id = -R*n_tot*(x_w*ln x_w + x_eg*ln x_eg)。
        仅与浓度有关；纯组分端点为 0。供变组分混合/稀释流程估算混合可逆熵。
        """
        w = float(mass_fraction)
        if w <= 1e-12:
            return 0.0
        if w >= 1.0 - 1e-12:
            return 0.0
        nw = (1.0 - w) / _M_W
        ne = w / _M_EG
        denom = nw + ne
        x_w, x_eg = nw / denom, ne / denom
        n_tot = 1000.0 * denom
        term = x_w * np.log(x_w) + x_eg * np.log(x_eg)
        return float(-_R * n_tot * term)

    def baseline(self) -> dict[str, float | None]:
        """环境基准 T0=25 °C 各浓度的 REFPROP 绝对焓/熵（㶲公式用）。"""
        return {
            "h0": None if self.baseline_h0 is None else self.baseline_h0.tolist(),
            "s0": None if self.baseline_s0 is None else self.baseline_s0.tolist(),
        }

    def excess(self, vol_index: int, t_index: int) -> dict[str, float | bool | None]:
        """超额焓/熵参考分项（不叠加进总表 H/S）；不可用格返回 NaN/False。"""
        if self.excess_hE is None:
            return {"hE": None, "sE": None, "valid": None}
        return {
            "hE": float(self.excess_hE[vol_index, t_index]),
            "sE": float(self.excess_sE[vol_index, t_index]),
            "valid": bool(self.excess_valid[vol_index, t_index]),
        }

    def at(self, vol_index: int, t_index: int) -> dict[str, float]:
        """固定节点取值；返回 {物性名: 值}，h/s 也按名取。"""
        out = {name: float(self.values[vol_index, k, t_index]) for k, name in enumerate(self.property_names)}
        out["s"] = float(self.s[vol_index, t_index])
        return out

    def at_many(self, vol_index: int, t_c) -> dict[str, np.ndarray]:
        """固定浓度、任意温度数组的线性插值；温度超出表覆盖返回 NaN，不钳制。"""
        t = np.asarray(t_c, dtype=float)
        inside = np.isfinite(t) & (t >= self._t0) & (t <= float(self.T_C[-1]))
        t_safe = np.where(inside, t, self._t0)
        pos = (t_safe - self._t0) / self._dt
        j0 = np.floor(pos).astype(int)
        j0 = np.clip(j0, 0, len(self.T_C) - 2)
        frac = pos - j0
        out = {}
        for k, name in enumerate(self.property_names):
            y0 = self.values[vol_index, k, j0]
            y1 = self.values[vol_index, k, j0 + 1]
            y = np.where(
                frac <= _T_SNAP,
                y0,
                np.where(frac >= 1.0 - _T_SNAP, y1, y0 + frac * (y1 - y0)),
            )
            out[name] = np.where(inside, y, np.nan)
        s0 = self.s[vol_index, j0]
        s1 = self.s[vol_index, j0 + 1]
        s_y = np.where(
            frac <= _T_SNAP,
            s0,
            np.where(frac >= 1.0 - _T_SNAP, s1, s0 + frac * (s1 - s0)),
        )
        out["s"] = np.where(inside, s_y, np.nan)
        return out

    def sample(self, vol_pct: float, t_c: float) -> dict[str, float]:
        """任意浓度/温度的 bilinear 取样（advisory）；越界返回 NaN，不钳制。"""
        v = float(vol_pct)
        t = float(t_c)
        missing = {name: float("nan") for name in self.property_names}
        missing["s"] = float("nan")
        if not np.isfinite(v) or not np.isfinite(t):
            return missing
        if v < float(self.vol_pct[0]) or v > float(self.vol_pct[-1]):
            return missing
        if t < self._t0 or t > float(self.T_C[-1]):
            return missing
        i0, i1, f_v = self._vol_bracket(v)
        j0, j1, f_t = self._t_bracket(t)
        out = {}
        for k, name in enumerate(self.property_names):
            y00 = self._blend(self.values[i0, k, j0], self.values[i0, k, j1], f_t)
            y10 = self._blend(self.values[i1, k, j0], self.values[i1, k, j1], f_t)
            out[name] = self._blend(y00, y10, f_v)
        s00 = self._blend(self.s[i0, j0], self.s[i0, j1], f_t)
        s10 = self._blend(self.s[i1, j0], self.s[i1, j1], f_t)
        out["s"] = self._blend(s00, s10, f_v)
        return out

    def quality_envelope(self, prop: str, max_class: int | str = QUALITY["limited"]) -> np.ndarray:
        """现算每浓度 min_c/max_c，不落盘；shape (21, 2)，无格为 NaN。"""
        if isinstance(max_class, str):
            max_class = QUALITY[max_class]
        if prop in ("rho", "mu", "cp", "k"):
            k = self._prop_index(prop)
            quality = self.quality_class[:, :, k]
            valid = self.property_valid[:, :, k]
        elif prop in ("h", "s"):
            k = 0 if prop == "h" else 1
            quality = self.thermo_quality_class[:, :, k]
            valid = self.thermo_valid[:, :, k]
        else:
            return np.full((len(self.vol_pct), 2), np.nan)
        out = np.full((len(self.vol_pct), 2), np.nan)
        for i in range(len(self.vol_pct)):
            mask = valid[i] & (quality[i] <= max_class)
            if mask.any():
                out[i, 0] = self.T_C[mask].min()
                out[i, 1] = self.T_C[mask].max()
        return out

    def h_from_cp(self, vol_pct: float, t_c: float) -> float:
        """旧口径显热增量：从 0 °C 梯形积分 cp；越界或相态无效返回 NaN。

        注意：这是相对 0 °C 的显热增量，**不是**总表 H（总表含 T0 基准 h0 + 显热 +
        离线校正）。新流程请直接取表 `h`；本方法仅保留作历史回退对照。
        """
        v = float(vol_pct)
        if not np.isfinite(v) or v < float(self.vol_pct[0]) or v > float(self.vol_pct[-1]):
            return float("nan")
        i0, i1, f_v = self._vol_bracket(v)
        cp_i = self.values[i0, self._prop_index("cp"), :]
        cp_j = self.values[i1, self._prop_index("cp"), :]
        if f_v == 0.0:
            cp = cp_i.copy()
        elif f_v == 1.0:
            cp = cp_j.copy()
        else:
            cp = cp_i + f_v * (cp_j - cp_i)
        target = float(t_c)
        if target == 0.0:
            return 0.0
        if not np.isfinite(target) or target > float(self.T_C[-1]) or target < float(self.T_C[0]):
            return float("nan")
        if target > 0:
            xs = np.concatenate(([0.0], self.T_C[(self.T_C > 0) & (self.T_C < target)], [target]))
        else:
            xs = np.concatenate(([target], self.T_C[(self.T_C > target) & (self.T_C < 0)], [0.0]))
        ys = np.interp(xs, self.T_C, cp)
        area = float(np.trapezoid(ys, xs))
        return area if target > 0 else -area
