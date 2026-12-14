"""egasp 物性内核 — TP5 / SR-1 固定浓度表。

两个数据源共享同一套运行时数组契约：``(浓度, 5, 温度)``，物性顺序由
``property_names`` 给出，调用方按名取值。默认数据源是 EGW-TP5。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from egasp.data.egw_sr1 import SR1Runtime
from egasp.data.egw_tp5 import TP5Runtime
from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError

DATASETS = ("tp5", "sr1")
_DATASET_ALIASES = {
    "tp5": "tp5",
    "egw-tp5": "tp5",
    "egw.tp5": "tp5",
    "sr1": "sr1",
    "egw-sr1": "sr1",
    "egw.sr1": "sr1",
    "sr-1": "sr1",
}


def normalize_dataset(dataset: str = "tp5") -> str:
    """把用户可读的数据源名统一为 ``tp5`` / ``sr1``；默认 tp5。"""
    key = str(dataset).strip().lower()
    try:
        return _DATASET_ALIASES[key]
    except KeyError as exc:
        raise ValueError(f"unknown dataset {dataset!r}; choose from {DATASETS}") from exc


_RUNTIMES: dict[str, TP5Runtime | SR1Runtime] = {}
_RUNTIME_PATHS: dict[str, Path] = {}


def _runtime_path(dataset: str) -> Path:
    """返回当前环境变量或默认包目录的绝对路径，用于缓存失效判断。"""
    runtime_cls = TP5Runtime if dataset == "tp5" else SR1Runtime
    configured = os.environ.get(runtime_cls._ENV_VAR)
    if configured:
        return Path(configured).resolve()
    return (Path(__file__).resolve().parent / "data" / runtime_cls._PACKAGE_NAME).resolve()


def clear_runtime_cache() -> None:
    """清空运行时与编译切片缓存；切换 EGASP_*_PACKAGE 后调用。"""
    _RUNTIMES.clear()
    _RUNTIME_PATHS.clear()
    _compile_cached.cache_clear()


def get_runtime(dataset: str = "tp5") -> TP5Runtime | SR1Runtime:
    """返回指定数据源的只读运行时；包路径变化时自动失效。"""
    key = normalize_dataset(dataset)
    path = _runtime_path(key)
    if key not in _RUNTIMES or _RUNTIME_PATHS.get(key) != path:
        _RUNTIMES[key] = TP5Runtime() if key == "tp5" else SR1Runtime()
        _RUNTIME_PATHS[key] = path
        _compile_cached.cache_clear()
    return _RUNTIMES[key]


@dataclass(frozen=True)
class CompiledMixture:
    """固定体积分数的表；``table`` 顺序与 ``property_names`` 一致。"""

    dataset: str
    vol_pct: float
    property_names: tuple[str, ...]
    T_C: np.ndarray
    table: np.ndarray  # (5, 176)，按 property_names 排列
    quality: np.ndarray  # (5, 176) int8
    phase: np.ndarray  # (176,) int8
    valid: np.ndarray  # (5, 176) bool，相邻两浓度列保守有效掩码
    _name_index: dict[str, int]  # property_names 到行号的缓存映射

    def evaluate(self, T: float | np.ndarray) -> np.ndarray:
        arr = np.asarray(T, dtype=np.float64)
        if not np.all(np.isfinite(arr)):
            raise InvalidInputError("温度必须是有限数值")
        if arr.size and (arr.min() < self.T_C[0] or arr.max() > self.T_C[-1]):
            raise PropertyOutOfRangeError(
                float(arr.min() if arr.min() < self.T_C[0] else arr.max()), self.T_C[0], self.T_C[-1], param="温度"
            )
        shape = arr.shape
        flat = arr.reshape(-1)
        out = np.empty((len(self.property_names), flat.size), dtype=np.float64)
        phase_bad = self.phase == 1
        # 最近温度节点只依赖温度数组，与物性无关，循环外计算一次。
        j = np.clip(np.argmin(np.abs(self.T_C[None, :] - flat[:, None]), axis=1), 0, len(self.T_C) - 1)
        for k in range(len(self.property_names)):
            out[k] = np.interp(flat, self.T_C, self.table[k])
            out[k][~self.valid[k][j] | phase_bad[j]] = np.nan
        if not shape:
            return out[:, 0]
        return out.reshape((len(self.property_names), *shape))

    def property(self, name: str) -> np.ndarray:
        if name not in self._name_index:
            raise KeyError(name)
        return self.table[self._name_index[name]].copy()

    def rho(self, T: float | np.ndarray) -> float | np.ndarray:
        return self._one("rho", T)

    def mu(self, T: float | np.ndarray) -> float | np.ndarray:
        return self._one("mu", T)

    def cp(self, T: float | np.ndarray) -> float | np.ndarray:
        return self._one("cp", T)

    def k(self, T: float | np.ndarray) -> float | np.ndarray:
        return self._one("k", T)

    def h(self, T: float | np.ndarray) -> float | np.ndarray:
        return self._one("h", T)

    def _one(self, name: str, T: float | np.ndarray) -> float | np.ndarray:
        values = dict(zip(self.property_names, self.evaluate(T), strict=False))[name]
        return float(values) if np.ndim(values) == 0 else values


def compile_mixture(vol_pct: float, dataset: str = "tp5") -> CompiledMixture:
    """按体积分数（0–100）构造固定浓度切片；默认 TP5。"""
    value = float(vol_pct)
    if not np.isfinite(value):
        raise InvalidInputError(f"体积分数必须是有限数值，得到 {vol_pct!r}")
    if value < 0.0 or value > 100.0:
        raise PropertyOutOfRangeError(value, 0.0, 100.0, param="体积分数")
    return _compile_cached(normalize_dataset(dataset), value)


def compile_tp5_mixture(vol_pct: float) -> CompiledMixture:
    """TP5 数据源快捷入口；``vol_pct`` 为 0–100 体积百分数。"""
    return compile_mixture(vol_pct, "tp5")


def compile_sr1_mixture(vol_pct: float) -> CompiledMixture:
    """SR-1 数据源快捷入口；``vol_pct`` 为 0–100 体积百分数。"""
    return compile_mixture(vol_pct, "sr1")


def compile_mixture_fraction(fraction: float, dataset: str = "tp5") -> CompiledMixture:
    """按 0–1 小数体积分数构造切片，作为旧版 50 vol% 语义的迁移入口。"""
    value = float(fraction)
    if not np.isfinite(value):
        raise InvalidInputError(f"体积分数必须是有限数值，得到 {fraction!r}")
    if value < 0.0 or value > 1.0:
        raise PropertyOutOfRangeError(value, 0.0, 1.0, param="体积分数")
    return compile_mixture(value * 100.0, dataset)


@lru_cache(maxsize=128)
def _compile_cached(dataset: str, vol_pct: float) -> CompiledMixture:
    runtime = get_runtime(dataset)
    i0, i1, f = runtime._vol_bracket(vol_pct)  # noqa: SLF001 - 同包适配层内部索引
    names = runtime.property_names
    # 直接取相邻两浓度列的源表行，避免 property() 整行拷贝后只留两行。
    table = np.empty((len(names), len(runtime.T_C)), dtype=np.float64)
    for _name, k in runtime._index.items():  # noqa: SLF001
        table[k] = (1.0 - f) * runtime._values[i0, k, :] + f * runtime._values[i1, k, :]  # noqa: SLF001
    quality_rows = []
    valid_rows = []
    for name in names:
        if name in ("rho", "mu", "cp", "k"):
            k = runtime._index[name]  # noqa: SLF001
            quality_rows.append(np.maximum(runtime._quality[i0, :, k], runtime._quality[i1, :, k]))  # noqa: SLF001
            valid_rows.append(runtime._valid[i0, :, k] & runtime._valid[i1, :, k])  # noqa: SLF001
        # h 走 thermo 第 0 列；第 1 列对应预留的熵 s，当前 property_names 不导出 s。
        elif name in ("h", "s"):
            k = 0 if name == "h" else 1
            quality_rows.append(np.maximum(runtime._thermo_quality[i0, :, k], runtime._thermo_quality[i1, :, k]))  # noqa: SLF001
            valid_rows.append(runtime._thermo_valid[i0, :, k] & runtime._thermo_valid[i1, :, k])  # noqa: SLF001
        else:
            quality_rows.append(np.full(len(runtime.T_C), 4, dtype=np.int8))
            valid_rows.append(np.zeros(len(runtime.T_C), dtype=bool))
    quality = np.stack(quality_rows, axis=0)
    valid = np.stack(valid_rows, axis=0)
    phase = np.maximum(runtime._phase[i0], runtime._phase[i1])  # noqa: SLF001
    for arr in (table, quality, phase, valid):
        arr.flags.writeable = False
    return CompiledMixture(
        dataset=dataset,
        vol_pct=float(vol_pct),
        property_names=names,
        T_C=runtime.T_C.copy(),
        table=table,
        quality=quality,
        phase=phase,
        valid=valid,
        _name_index={name: i for i, name in enumerate(names)},
    )
