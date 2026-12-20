"""egasp 物性内核 — 固定浓度视图。

调用方按 ``property_names`` 六项物性名取值，求值直接委托内嵌系数模型；
对外统一暴露六项 ``property_names``。标量接口不依赖 numpy；数组/批量接口
才按需加载 numpy。温度单位 ``temp_unit`` 可取 ``"C"``（默认）或 ``"K"``。
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from functools import lru_cache
from typing import TYPE_CHECKING, Any

from egasp.data.runtime_adapter import RuntimeAdapter, SR1Runtime, TP5Runtime, require_numpy
from egasp.exceptions import InvalidInputError
from egasp.validate import (
    clamp_or_raise,
    is_scalar_real,
    normalize_temp_unit,
    require_scalar_real,
    temperature_offset,
    validate_prop_key,
)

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
        raise InvalidInputError(f"unknown dataset {dataset!r}; choose from {DATASETS}", value=dataset) from exc


_RUNTIMES: dict[str, RuntimeAdapter] = {}
_RUNTIME_LOCK = threading.Lock()


def clear_runtime_cache() -> None:
    """清空运行时与编译切片缓存（并发安全）。"""
    with _RUNTIME_LOCK:
        _RUNTIMES.clear()
        _compile_cached.cache_clear()


def get_runtime(dataset: str = "tp5") -> RuntimeAdapter:
    """返回指定数据源的只读运行时（单例缓存，首次构造加锁）；内嵌模型按需导入。"""
    key = normalize_dataset(dataset)
    runtime = _RUNTIMES.get(key)
    if runtime is not None:
        return runtime
    with _RUNTIME_LOCK:
        runtime = _RUNTIMES.get(key)
        if runtime is None:
            runtime = TP5Runtime() if key == "tp5" else SR1Runtime()
            _RUNTIMES[key] = runtime
    return runtime


def _temperature_array(np: Any, T: Any) -> Any:
    """把数组温度入口统一成 float64 ndarray；字符串/布尔/复数等非实数类型一律拒绝。"""
    raw = np.asarray(T)
    if raw.dtype.kind not in "iuf":
        raise InvalidInputError(f"温度必须是实数或实数数组，得到 {T!r}", value=T)
    return raw.astype(np.float64, copy=False)


@dataclass(frozen=True)
class CompiledMixture:
    """固定体积分数与温度单位的物性求值视图；结果顺序与 ``property_names`` 一致。"""

    dataset: str
    volume_fraction: float
    temp_unit: str
    property_names: tuple[str, ...]
    _runtime: RuntimeAdapter = field(repr=False, compare=False)

    @property
    def _offset(self) -> float:
        return temperature_offset(self.temp_unit)

    def _celsius_array(self, T: Any) -> Any:
        np = require_numpy()
        arr = _temperature_array(np, T)
        offset = self._offset
        return arr - offset if offset else arr

    def _values_at(self, T: Any) -> tuple[tuple[int, ...], dict[str, np.ndarray]]:
        """把任意形状温度数组交给批量求值（含有限性与有效域校验），返回 (形状, 物性字典)。"""
        arr = self._celsius_array(T)
        values = self._runtime.at_many(self.volume_fraction, arr.reshape(-1))
        return arr.shape, values

    def evaluate(self, T: float | np.ndarray) -> np.ndarray:
        """数组/向量接口（需要 numpy）：返回形状 (6, *T.shape) 的 ndarray。"""
        np = require_numpy()
        shape, values = self._values_at(T)
        out = np.stack([values[name] for name in self.property_names], axis=0)
        return out.reshape((len(self.property_names), *shape))

    def to_dict(self, T: float | np.ndarray) -> dict[str, Any]:
        """按物性名返回六物性；标量 T 走标量快速路径（无 numpy 也可用）。"""
        offset = self._offset
        if is_scalar_real(T):
            celsius = require_scalar_real(T, param="温度") - offset
            return self._runtime.props_scalar(self.volume_fraction, celsius)
        np = require_numpy()
        arr = _temperature_array(np, T)
        if arr.ndim == 0:
            return self._runtime.props_scalar(self.volume_fraction, float(arr) - offset)
        celsius = arr - offset if offset else arr
        values = self._runtime.at_many(self.volume_fraction, celsius.reshape(-1))
        return {name: values[name].reshape(arr.shape) for name in self.property_names}

    def prop(self, name: str, T: float | np.ndarray) -> float | np.ndarray:
        """单个物性：标量 T 走标量快速路径；数组 T 返回同形状 ndarray。"""
        name = validate_prop_key(name)
        offset = self._offset
        if is_scalar_real(T):
            celsius = require_scalar_real(T, param="温度") - offset
            return self._runtime.prop_scalar(name, self.volume_fraction, celsius)
        np = require_numpy()
        arr = _temperature_array(np, T)
        if arr.ndim == 0:
            return self._runtime.prop_scalar(name, self.volume_fraction, float(arr) - offset)
        celsius = arr - offset if offset else arr
        values = self._runtime.at_many(self.volume_fraction, celsius.reshape(-1))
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


def compile_mixture(volume_fraction: float, dataset: str = "tp5", *, temp_unit: str = "C") -> CompiledMixture:
    """按体积分数（0–1 小数）构造固定浓度视图；``temp_unit`` 为 ``"C"`` / ``"K"``。"""
    value = clamp_or_raise(require_scalar_real(volume_fraction, param="体积分数"), 0.0, 1.0, param="体积分数")
    return _compile_cached(normalize_dataset(dataset), value, normalize_temp_unit(temp_unit))


def compile_tp5_mixture(volume_fraction: float, *, temp_unit: str = "C") -> CompiledMixture:
    """TP5 数据源快捷入口；``volume_fraction`` 为 0–1 体积分数。"""
    return compile_mixture(volume_fraction, "tp5", temp_unit=temp_unit)


def compile_sr1_mixture(volume_fraction: float, *, temp_unit: str = "C") -> CompiledMixture:
    """SR-1 数据源快捷入口（仅 Python 库 API）；``volume_fraction`` 为 0–1 体积分数。"""
    return compile_mixture(volume_fraction, "sr1", temp_unit=temp_unit)


@lru_cache(maxsize=256)
def _compile_cached(dataset: str, volume_fraction: float, temp_unit: str) -> CompiledMixture:
    runtime = get_runtime(dataset)
    return CompiledMixture(
        dataset=dataset,
        volume_fraction=float(volume_fraction),
        temp_unit=temp_unit,
        property_names=runtime.property_names,
        _runtime=runtime,
    )
