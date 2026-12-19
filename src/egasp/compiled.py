"""egasp 物性内核 — 固定浓度视图。

调用方按 ``property_names`` 六项物性名取值，求值直接委托内嵌系数模型；
对外统一暴露六项 ``property_names``。标量接口不依赖 numpy；数组/批量接口
才按需加载 numpy。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache
from numbers import Real
from typing import TYPE_CHECKING, Any

from egasp.data.runtime_adapter import RuntimeAdapter, require_numpy
from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError
from egasp.validate import TEMP_MAX, TEMP_MIN

if TYPE_CHECKING:
    import numpy as np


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
        raise InvalidInputError(f"unknown dataset {dataset!r}; choose from {DATASETS}") from exc


_RUNTIMES: dict[str, RuntimeAdapter] = {}


def clear_runtime_cache() -> None:
    """清空运行时与编译切片缓存。"""
    _RUNTIMES.clear()
    _compile_cached.cache_clear()


def get_runtime(dataset: str = "tp5") -> RuntimeAdapter:
    """返回指定数据源的只读运行时（单例缓存）；按需导入对应内嵌模型模块。"""
    key = normalize_dataset(dataset)
    runtime = _RUNTIMES.get(key)
    if runtime is None:
        if key == "tp5":
            from egasp.data.egw_tp5 import TP5Runtime

            runtime = TP5Runtime()
        else:
            from egasp.data.egw_sr1 import SR1Runtime

            runtime = SR1Runtime()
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
        """数组/向量接口（需要 numpy）：返回形状 (6, *T.shape) 的 ndarray。"""
        np = require_numpy()
        arr = np.asarray(T, dtype=np.float64)
        if not np.all(np.isfinite(arr)):
            raise InvalidInputError("温度必须是有限数值")
        if arr.size and (arr.min() < TEMP_MIN or arr.max() > TEMP_MAX):
            outlier = float(arr.min() if arr.min() < TEMP_MIN else arr.max())
            raise PropertyOutOfRangeError(outlier, TEMP_MIN, TEMP_MAX, param="温度")
        shape = arr.shape
        flat = arr.reshape(-1)
        values = self._runtime.at_many(self.volume_fraction, flat)
        out = np.stack([values[name] for name in self.property_names], axis=0)
        if not shape:
            return out[:, 0]
        return out.reshape((len(self.property_names), *shape))

    def to_dict(self, T: float | np.ndarray) -> dict[str, Any]:
        """按物性名返回六物性；标量 T 走标量快速路径（无 numpy 也可用）。"""
        if isinstance(T, Real) and not isinstance(T, bool):
            return dict(self._runtime.props_scalar(self.volume_fraction, float(T)))
        np = require_numpy()
        arr = np.asarray(T, dtype=np.float64)
        if arr.ndim == 0:
            return dict(self._runtime.props_scalar(self.volume_fraction, float(arr)))
        shape = arr.shape
        values = self._runtime.at_many(self.volume_fraction, arr.reshape(-1))
        return {name: values[name].reshape(shape) for name in self.property_names}

    def prop(self, name: str, T: float | np.ndarray) -> float | np.ndarray:
        """单个物性：标量 T 走标量快速路径；数组 T 返回同形状 ndarray。"""
        if name not in self.property_names:
            raise InvalidInputError(f"未知物性 {name!r}，可选: {'/'.join(self.property_names)}")
        if isinstance(T, Real) and not isinstance(T, bool):
            return self._runtime.prop_scalar(name, self.volume_fraction, float(T))
        np = require_numpy()
        arr = np.asarray(T, dtype=np.float64)
        if arr.ndim == 0:
            return self._runtime.prop_scalar(name, self.volume_fraction, float(arr))
        if not np.all(np.isfinite(arr)):
            raise InvalidInputError("温度必须是有限数值")
        if arr.size and (arr.min() < TEMP_MIN or arr.max() > TEMP_MAX):
            outlier = float(arr.min() if arr.min() < TEMP_MIN else arr.max())
            raise PropertyOutOfRangeError(outlier, TEMP_MIN, TEMP_MAX, param="温度")
        values = self._runtime.at_many(self.volume_fraction, arr.reshape(-1))
        return values[name].reshape(arr.shape)

    def rho(self, T: float | np.ndarray) -> float | np.ndarray:
        return self.prop("rho", T)

    def mu(self, T: float | np.ndarray) -> float | np.ndarray:
        return self.prop("mu", T)

    def cp(self, T: float | np.ndarray) -> float | np.ndarray:
        return self.prop("cp", T)

    def k(self, T: float | np.ndarray) -> float | np.ndarray:
        return self.prop("k", T)

    def h(self, T: float | np.ndarray) -> float | np.ndarray:
        return self.prop("h", T)

    def s(self, T: float | np.ndarray) -> float | np.ndarray:
        return self.prop("s", T)


def compile_mixture(volume_fraction: float, dataset: str = "tp5") -> CompiledMixture:
    """按体积分数（0–1 小数）构造固定浓度视图。"""
    value = float(volume_fraction)
    if not math.isfinite(value):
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
