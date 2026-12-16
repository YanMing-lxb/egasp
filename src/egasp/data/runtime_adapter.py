"""固定浓度运行时数据包的共享适配层。

TP5 与 SR-1 的数组契约相同（21 × 5 × 176、按 ``property_names`` 取名），
差异只在包名、版本标签和元数据；索引、插值、质量/相态查询都收敛到这里。
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

from egasp.data import _runtime_core as core
from egasp.exceptions import InvalidInputError, RuntimeDataError
from egasp.validate import check_finite

_EXPECTED_PROPERTIES = ("rho", "mu", "cp", "k", "h")

# 环境基准参考温度（与 metadata/model 的 h_reference_c / s_reference_c 对齐）。
_T0_C = 25.0
# T0 节点 h/s 与离线绝对基准 h0/s0 的残差判定阈值（J/kg, J/(kg·K)）。
_REF_TOL = 1.0


def _finite_metadata_number(value: object, name: str, label: str) -> float:
    """metadata 数值字段必须是有限 int/float（拒绝字符串与布尔）。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} metadata.{name} must be a finite number")
    number = float(value)
    if not np.isfinite(number):
        raise ValueError(f"{label} metadata.{name} must be a finite number")
    return number


def _fraction_array(value: float | np.ndarray, *, name: str, upper: float) -> np.ndarray:
    """把公开浓度入口统一成有限、在 [0, upper] 内的 float64 数组。"""
    arr = np.asarray(value, dtype=np.float64)
    if not np.all(np.isfinite(arr)):
        raise InvalidInputError(f"{name}必须是有限数值，得到 {value!r}")
    if np.any(arr < 0.0) or np.any(arr > upper):
        raise ValueError(f"{name} {value!r} outside [0, {upper}]")
    return arr


class RuntimeAdapter:
    """固定浓度运行时表的只读视图，由具体数据源子类配置包路径。

    异常口径（适配层）：NaN/Inf 输入抛 ``InvalidInputError``；有限值越界抛
    裸 ``ValueError``。上层 ``EGASP`` / CLI 入口把越界归一为
    ``PropertyOutOfRangeError``，两层不要混作同一类型捕获。
    """

    _ENV_VAR: str = ""
    _PACKAGE_NAME: str = ""
    _LABEL: str = ""
    _RUNTIME_NPZ: str = ""
    _METADATA: str = ""

    @staticmethod
    def _require_shape(name: str, array: np.ndarray, expected: tuple[int, ...]) -> None:
        if array.shape != expected:
            raise ValueError(f"{name} shape mismatch: {array.shape} != {expected}")

    def __init__(self, package: str | Path | None = None) -> None:
        default = Path(__file__).resolve().with_name(self._PACKAGE_NAME)
        root = Path(os.environ.get(self._ENV_VAR, package or default))
        runtime = root / "tables" / "runtime"
        if not runtime.exists():
            raise RuntimeDataError(f"{self._LABEL} runtime package not found: {root}")
        self.package = root
        try:
            self._init_payload(runtime, root)
        except RuntimeDataError:
            raise
        except (FileNotFoundError, OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise RuntimeDataError(f"{self._LABEL} 数据包损坏或契约不符: {exc}") from exc

    def _init_payload(self, runtime: Path, root: Path) -> None:
        """读取并校验运行时数据包；构造期裸异常由 ``__init__`` 收口为 RuntimeDataError。"""
        self.metadata = json.loads((runtime / self._METADATA).read_text(encoding="utf-8"))
        model = json.loads((root / "equation" / "model.json").read_text(encoding="utf-8"))
        with np.load(runtime / self._RUNTIME_NPZ) as data:
            self.vol_pct = np.array(data["vol_pct"], dtype=np.float64)
            self.mass_pct = np.array(data["mass_pct"], dtype=np.float64)
            self.T_C = np.array(data["T_C"], dtype=np.float64)
            self.property_names = tuple(str(x) for x in data["property_names"])
            self._values = np.array(data["values"], dtype=np.float64)
            self._s = np.array(data["s"], dtype=np.float64)
            self._phase = np.array(data["phase_status"], dtype=np.int8)
            self._valid = np.array(data["property_valid"], dtype=bool)
            self._quality = np.array(data["quality_class"], dtype=np.int8)
            self._thermo_valid = np.array(data["thermo_valid"], dtype=bool)
            self._thermo_quality = np.array(data["thermo_quality_class"], dtype=np.int8)
            self._baseline_h0 = np.array(data["baseline_h0"], dtype=np.float64)
            self._baseline_s0 = np.array(data["baseline_s0"], dtype=np.float64)
        surface = model.get("phase_surface", {})
        try:
            self.freezing_c = np.asarray(surface["freezing_c"], dtype=np.float64)
            self.boiling_c = np.asarray(surface["boiling_c"], dtype=np.float64)
        except (KeyError, TypeError) as exc:
            raise ValueError("model.phase_surface missing freezing_c/boiling_c") from exc
        if len(self.freezing_c) != len(self.vol_pct) or len(self.boiling_c) != len(self.vol_pct):
            raise ValueError("model.phase_surface length mismatch")
        if len(self.vol_pct) < 2 or len(self.T_C) < 2:
            raise ValueError("runtime grids require at least two nodes")
        if self.property_names != _EXPECTED_PROPERTIES:
            raise ValueError(f"property_names mismatch: {self.property_names} != {_EXPECTED_PROPERTIES}")
        n_vol = len(self.vol_pct)
        n_t = len(self.T_C)
        self._require_shape("vol_pct", self.vol_pct, (n_vol,))
        self._require_shape("mass_pct", self.mass_pct, (n_vol,))
        self._require_shape("T_C", self.T_C, (n_t,))
        self._require_shape("freezing_c", self.freezing_c, (n_vol,))
        self._require_shape("boiling_c", self.boiling_c, (n_vol,))
        if not np.all(np.isfinite(self.vol_pct)) or not np.all(np.isfinite(self.mass_pct)):
            raise ValueError("concentration grids must be finite")
        if not np.all(np.isfinite(self.T_C)) or not np.all(np.diff(self.T_C) > 0):
            raise ValueError("T_C must be finite and strictly increasing")
        if not np.all(np.diff(self.vol_pct) > 0):
            raise ValueError("vol_pct must be strictly increasing")
        self._require_shape("values", self._values, (n_vol, len(self.property_names), n_t))
        self._require_shape("s", self._s, (n_vol, n_t))
        self._require_shape("phase_status", self._phase, (n_vol, n_t))
        self._require_shape("property_valid", self._valid, (n_vol, n_t, 4))
        self._require_shape("quality_class", self._quality, (n_vol, n_t, 4))
        self._require_shape("thermo_valid", self._thermo_valid, (n_vol, n_t, 2))
        self._require_shape("thermo_quality_class", self._thermo_quality, (n_vol, n_t, 2))
        self._index = {name: i for i, name in enumerate(self.property_names)}
        legend = self.metadata.get("quality_class_legend")
        if not isinstance(legend, dict) or not legend:
            raise ValueError("metadata.quality_class_legend must be a non-empty mapping")
        try:
            self._quality_name = {int(code): str(name) for name, code in legend.items()}
        except (TypeError, ValueError) as exc:
            raise ValueError("metadata.quality_class_legend codes must be integers") from exc
        if len(set(self._quality_name)) != len(legend):
            raise ValueError("metadata.quality_class_legend contains duplicate codes")
        phase_legend = self.metadata.get("phase_status_legend")
        if not isinstance(phase_legend, dict) or not {"0", "1"} <= set(phase_legend):
            raise ValueError("metadata.phase_status_legend must define '0' and '1'")
        if not np.all(np.isin(self._phase, (0, 1))):
            raise ValueError("phase_status values must be 0 or 1")
        valid_codes = tuple(self._quality_name)
        if not np.all(np.isin(self._quality, valid_codes)) or not np.all(np.isin(self._thermo_quality, valid_codes)):
            raise ValueError("quality_class values must be defined in metadata.quality_class_legend")
        self._require_shape("baseline_h0", self._baseline_h0, (n_vol,))
        self._require_shape("baseline_s0", self._baseline_s0, (n_vol,))
        if not np.all(np.isfinite(self._baseline_h0)) or not np.all(np.isfinite(self._baseline_s0)):
            raise ValueError("baseline_h0/baseline_s0 must be finite")
        composition = self.metadata.get("composition", {})
        if not isinstance(composition, dict):
            raise ValueError("metadata.composition must be a mapping")
        try:
            self.rho_w20 = float(composition["rho_w20_c"])
            self.rho_eg20 = float(composition["rho_eg20_c"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("metadata.composition missing rho_w20_c/rho_eg20_c") from exc
        if not np.isfinite(self.rho_w20) or not np.isfinite(self.rho_eg20) or min(self.rho_w20, self.rho_eg20) <= 0:
            raise ValueError("metadata.composition densities must be finite and positive")
        reference_c = _finite_metadata_number(self.metadata.get("h_reference_c"), "h_reference_c", self._LABEL)
        reference_s = _finite_metadata_number(self.metadata.get("s_reference_c"), "s_reference_c", self._LABEL)
        if abs(reference_c - _T0_C) > _REF_TOL:
            raise ValueError(f"{self._LABEL} requires h_reference_c = {_T0_C}")
        if abs(reference_s - _T0_C) > _REF_TOL:
            raise ValueError(f"{self._LABEL} requires s_reference_c = {_T0_C}")
        j0 = int(np.argmin(np.abs(self.T_C - _T0_C)))
        h_ref_dev = float(np.nanmax(np.abs(self._values[:, self._index["h"], j0] - self._baseline_h0)))
        s_ref_dev = float(np.nanmax(np.abs(self._s[:, j0] - self._baseline_s0)))
        if not np.isfinite(h_ref_dev) or h_ref_dev > _REF_TOL:
            raise ValueError(f"{self._LABEL} h(T0) does not match offline baseline h0 (dev={h_ref_dev:.3e})")
        if not np.isfinite(s_ref_dev) or s_ref_dev > _REF_TOL:
            raise ValueError(f"{self._LABEL} s(T0) does not match offline baseline s0 (dev={s_ref_dev:.3e})")

    # -- 浓度换算 ---------------------------------------------------------
    def mass_fraction(self, vol_pct: float | np.ndarray) -> float | np.ndarray:
        """体积分数（0–100 vol%）→ 质量分数（0–1）。"""
        phi = _fraction_array(vol_pct, name="体积分数", upper=100.0) / 100.0
        mass = core.mass_fraction(phi, self.rho_w20, self.rho_eg20)
        return float(mass) if mass.ndim == 0 else mass

    def volume_fraction(self, mass: float | np.ndarray) -> float | np.ndarray:
        """质量分数（0–1）→ 体积分数（0–100 vol%）。"""
        m = _fraction_array(mass, name="质量分数", upper=1.0)
        volume = core.volume_fraction(m, self.rho_w20, self.rho_eg20)
        return float(volume) if volume.ndim == 0 else volume

    # -- 表取值 -----------------------------------------------------------
    def _vol_bracket(self, vol_pct: float) -> tuple[int, int, float]:
        """返回相邻节点 (i0, i1) 与线性权重 f；允许 0–100 任意体积分数。

        体积分数落在节点 1e-3 vol% 内时吸附到该节点，避免质量↔体积往返的
        ulp 误差把 95/90 vol% 插值到相邻空列（全 NaN）。
        """
        value = float(vol_pct)
        if not np.isfinite(value):
            raise InvalidInputError(f"体积分数必须是有限数值，得到 {vol_pct!r}")
        if value < self.vol_pct[0] or value > self.vol_pct[-1]:
            raise ValueError(f"vol_pct {value} outside [{self.vol_pct[0]}, {self.vol_pct[-1]}]")
        return core.vol_bracket(self.vol_pct, value)

    def phase_limits(self, vol_pct: float) -> tuple[float, float]:
        """任意体积分数的物理冻点 / 沸点（线性插值相界锚点）。"""
        value = float(check_finite(vol_pct, param="体积分数"))
        if value < self.vol_pct[0] or value > self.vol_pct[-1]:
            raise ValueError(f"vol_pct {value} outside [{self.vol_pct[0]}, {self.vol_pct[-1]}]")
        return (
            float(np.interp(value, self.vol_pct, self.freezing_c)),
            float(np.interp(value, self.vol_pct, self.boiling_c)),
        )

    def _t_index(self, T: float) -> int:
        value = float(check_finite(T, param="温度"))
        if value < self.T_C[0] or value > self.T_C[-1]:
            raise ValueError(f"T {value} outside [{self.T_C[0]}, {self.T_C[-1]}]")
        return int(np.argmin(np.abs(self.T_C - value)))

    def property(self, name: str) -> np.ndarray:
        """返回 (21, 176) 的指定物性数组，按 property_names 取名。"""
        if name not in self._index:
            raise KeyError(f"unknown property {name!r}; expected one of {self.property_names}")
        return self._values[:, self._index[name], :].copy()

    def _prop_valid(self, name: str) -> np.ndarray:
        """返回 (n_vol, n_t) 物性有效布尔；h 走热焓有效列，其余走 property_valid。"""
        if name in ("rho", "mu", "cp", "k"):
            return self._valid[:, :, self._index[name]]
        if name == "h":
            return self._thermo_valid[:, :, 0]
        return np.zeros((len(self.vol_pct), len(self.T_C)), dtype=bool)

    def _node_valid(self, name: str, i0: int, i1: int, j: int) -> bool:
        """相邻两浓度列在节点 j 处都有效时才保守判为有效。"""
        valid = self._prop_valid(name)
        return bool(valid[i0, j] and valid[i1, j])

    def at(self, vol_pct: float, T: float) -> dict[str, float]:
        """任意体积分数的五物性；先跨浓度线性插值，再在 1 °C 网格内插值。

        相态无效或物性无效格返回 NaN，不依赖源表数值是否填了哨兵值。
        """
        temp = float(check_finite(T, param="温度"))
        if temp < self.T_C[0] or temp > self.T_C[-1]:
            raise ValueError(f"T {temp} outside [{self.T_C[0]}, {self.T_C[-1]}]")
        i0, i1, f = self._vol_bracket(vol_pct)
        j = int(np.argmin(np.abs(self.T_C - temp)))
        phase_ok = bool(self._phase[i0, j] == 0 and self._phase[i1, j] == 0)
        out = {}
        for name, k in self._index.items():
            y = (1.0 - f) * self._values[i0, k, :] + f * self._values[i1, k, :]
            value = float(np.interp(temp, self.T_C, y))
            out[name] = value if (phase_ok and self._node_valid(name, i0, i1, j)) else float("nan")
        return out

    def at_many(self, vol_pct: float, T: np.ndarray) -> dict[str, np.ndarray]:
        """任意体积分数、批量温度的五物性；返回 dict[str, ndarray]。

        无效温度节点按相邻两浓度列保守掩码置 NaN。
        """
        i0, i1, f = self._vol_bracket(vol_pct)
        t = np.asarray(T, dtype=np.float64)
        if not np.all(np.isfinite(t)):
            raise InvalidInputError("温度数组中包含 NaN/Inf")
        if t.size and (t.min() < self.T_C[0] or t.max() > self.T_C[-1]):
            raise ValueError(f"T outside [{self.T_C[0]}, {self.T_C[-1]}]")
        phase_ok = (self._phase[i0, :] == 0) & (self._phase[i1, :] == 0)
        j = np.clip(np.argmin(np.abs(self.T_C[None, :] - t[:, None]), axis=1), 0, len(self.T_C) - 1)
        out = {}
        for name, k in self._index.items():
            y = (1.0 - f) * self._values[i0, k, :] + f * self._values[i1, k, :]
            raw = np.interp(t, self.T_C, y)
            valid = self._prop_valid(name)
            node_ok = (valid[i0, :] & valid[i1, :]) & phase_ok
            out[name] = np.where(node_ok[j], raw, np.nan)
        return out

    def h_interp(self, vol_pct: float, T: float) -> float:
        """直接插值运行时总表 h（含 T0 基准 h0 + 显热 + 离线校正）。"""
        return self.at(vol_pct, T)["h"]

    def h_from_cp(self, vol_pct: float, T: float) -> float:
        """旧口径显热增量：按体积分数插值 cp，再从 0 °C 梯形积分到 T。

        注意：这是相对 0 °C 的显热增量，**不是**总表 H（总表含 T0=25 °C 基准
        h0 + 显热 + 离线校正）。仅保留作历史回退对照，新流程直接取表 `h`。
        """
        i0, i1, f = self._vol_bracket(vol_pct)
        temp = float(check_finite(T, param="温度"))
        if temp == 0.0:
            return 0.0
        if temp > self.T_C[-1] or temp < self.T_C[0]:
            raise ValueError(f"T {temp} outside [{self.T_C[0]}, {self.T_C[-1]}]")
        cp = (1.0 - f) * self._values[i0, self._index["cp"], :] + f * self._values[i1, self._index["cp"], :]
        return core.cp_integral(self.T_C, cp, temp)

    def quality(self, vol_pct: float, T: float, prop: str) -> str:
        """返回指定物性在最近温度节点的质量分级名称；跨浓度取较差档。"""
        if prop not in self._index:
            raise KeyError(prop)
        i0, i1, _f = self._vol_bracket(vol_pct)
        j = self._t_index(T)
        if prop in ("rho", "mu", "cp", "k"):
            code = max(int(self._quality[i0, j, self._index[prop]]), int(self._quality[i1, j, self._index[prop]]))
        # h 走 thermo 第 0 列；第 1 列对应预留熵 s，当前不导出。
        elif prop in ("h", "s"):
            k = 0 if prop == "h" else 1
            code = max(int(self._thermo_quality[i0, j, k]), int(self._thermo_quality[i1, j, k]))
        else:
            return "not_applicable"
        return self._quality_name.get(code, "unknown")

    def phase(self, vol_pct: float, T: float) -> str:
        """返回 single_phase / phase_invalid；跨浓度时任一节点 invalid 即 invalid。"""
        i0, i1, _f = self._vol_bracket(vol_pct)
        j = self._t_index(T)
        code = max(int(self._phase[i0, j]), int(self._phase[i1, j]))
        legend = self.metadata.get("phase_status_legend", {"0": "single_phase", "1": "phase_invalid"})
        return str(legend.get(str(code), "unknown"))

    def quality_envelope(self, prop: str, max_class: str = "limited") -> np.ndarray:
        """现算每浓度满足 quality <= max_class 的温度包络，返回 (21,2) 的 min/max °C。

        不落盘；``max_class`` 可取 supported/limited/extrapolated。
        """
        if prop not in self._index:
            raise KeyError(prop)
        limit = self.metadata.get("quality_class_legend", {}).get(max_class)
        if limit is None:
            raise KeyError(f"unknown quality class {max_class!r}")
        if prop in ("rho", "mu", "cp", "k"):
            quality = self._quality[:, :, self._index[prop]]
            valid = self._valid[:, :, self._index[prop]]
        # h 走 thermo 第 0 列；第 1 列对应预留熵 s，当前不导出。
        elif prop in ("h", "s"):
            k = 0 if prop == "h" else 1
            quality = self._thermo_quality[:, :, k]
            valid = self._thermo_valid[:, :, k]
        else:
            return np.full((len(self.vol_pct), 2), np.nan)
        return core.quality_envelope(self.vol_pct, self.T_C, quality, valid, int(limit))
