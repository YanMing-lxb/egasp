"""egasp 物性内核 — 固定浓度视图。

调用方按 ``property_names`` 六项物性名取值，求值直接委托内嵌系数模型；
对外统一暴露六项 ``property_names``。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np

from egasp.data.egw_sr1 import SR1Runtime
from egasp.data.egw_tp5 import TP5Runtime
from egasp.data.runtime_adapter import RuntimeAdapter
from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError
from egasp.validate import TEMP_MAX, TEMP_MIN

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


def clear_runtime_cache() -> None:
    """清空运行时与编译切片缓存。"""
    _RUNTIMES.clear()
    _compile_cached.cache_clear()


def get_runtime(dataset: str = "tp5") -> TP5Runtime | SR1Runtime:
    """返回指定数据源的只读运行时（单例缓存）。"""
    key = normalize_dataset(dataset)
    runtime = _RUNTIMES.get(key)
    if runtime is None:
        runtime = TP5Runtime() if key == "tp5" else SR1Runtime()
        _RUNTIMES[key] = runtime
    return runtime


@dataclass(frozen=True)
class CompiledMixture:
    """固定体积分数的物性求值视图；结果顺序与 ``property_names`` 一致。"""

    dataset: str
    volume_fraction: float
    property_names: tuple[str, ...]
    _runtime: RuntimeAdapter = field(repr=False, compare=False)

    def evaluate(self, T: float | np.ndarray) -> np.ndarray:
        arr = np.asarray(T, dtype=np.float64)
        if not np.all(np.isfinite(arr)):
            raise InvalidInputError("温度必须是有限数值")
        if arr.size and (arr.min() < TEMP_MIN or arr.max() > TEMP_MAX):
            raise PropertyOutOfRangeError(
                float(arr.min() if arr.min() < TEMP_MIN else arr.max()), TEMP_MIN, TEMP_MAX, param="温度"
            )
        shape = arr.shape
        flat = arr.reshape(-1)
        values = self._runtime.at_many(self.volume_fraction, flat)
        out = np.stack([values[name] for name in self.property_names], axis=0)
        if not shape:
            return out[:, 0]
        return out.reshape((len(self.property_names), *shape))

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

    def s(self, T: float | np.ndarray) -> float | np.ndarray:
        return self._one("s", T)

    def _one(self, name: str, T: float | np.ndarray) -> float | np.ndarray:
        values = dict(zip(self.property_names, self.evaluate(T), strict=True))[name]
        return float(values) if np.ndim(values) == 0 else values


def compile_mixture(volume_fraction: float, dataset: str = "tp5") -> CompiledMixture:
    """按体积分数（0–1 小数）构造固定浓度视图。"""
    value = float(volume_fraction)
    if not np.isfinite(value):
        raise InvalidInputError(f"体积分数必须是有限数值，得到 {volume_fraction!r}")
    if value < 0.0 or value > 1.0:
        raise PropertyOutOfRangeError(value, 0.0, 1.0, param="体积分数")
    return _compile_cached(normalize_dataset(dataset), value)


def compile_tp5_mixture(volume_fraction: float) -> CompiledMixture:
    """TP5 数据源快捷入口；``volume_fraction`` 为 0–1 体积分数。"""
    return compile_mixture(volume_fraction, "tp5")


def compile_sr1_mixture(volume_fraction: float) -> CompiledMixture:
    """SR-1 数据源快捷入口；``volume_fraction`` 为 0–1 体积分数。"""
    return compile_mixture(volume_fraction, "sr1")


@lru_cache(maxsize=128)
def _compile_cached(dataset: str, volume_fraction: float) -> CompiledMixture:
    runtime = get_runtime(dataset)
    return CompiledMixture(
        dataset=dataset,
        volume_fraction=float(volume_fraction),
        property_names=runtime.property_names,
        _runtime=runtime,
    )
