"""内嵌数据包的加载与契约校验。

数据模块只保存混淆系数与声明；解码与求值由 :mod:`egasp._model` 独占实现。
本模块按需导入数据模块并校验数据集、版本、参考态与浓度换算，随后缓存
已编译的 ``Model``；``Mixture`` 通过 ``bind(mass)`` 获取固定浓度求值器。
"""

from __future__ import annotations

import importlib
import math
import threading
from typing import Any

from egasp._model import Model, decode_module
from egasp._properties import PROPERTY_UNITS, REFERENCE_TEMPERATURE_C
from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError, RuntimeDataError

DATASETS = ("tp5", "sr1")
_MODEL_PATHS = {
    "tp5": "egasp.data._egw_tp5",
    "sr1": "egasp.data._egw_sr1",
}
_REQUIRED_MODULE_ATTRS = (
    "DATASET_ID",
    "MODEL_VERSION",
    "CONVERSION",
    "_KEY_PREFIX",
    "_DIGEST",
    "_PARTS",
)


def normalize_dataset(dataset: str = "tp5") -> str:
    """校验数据集名；仅接受 ``tp5`` / ``sr1``。"""
    if not isinstance(dataset, str):
        raise InvalidInputError(f"无效数据集 {dataset!r}，可选值: tp5/sr1", value=dataset)
    key = dataset.strip().lower()
    if key not in _MODEL_PATHS:
        raise InvalidInputError(f"无效数据集 {dataset!r}，可选值: tp5/sr1", value=dataset)
    return key


class Dataset:
    """已校验并编译的数据集内核；``Mixture`` 通过 ``bind(mass)`` 持有求值器。"""

    __slots__ = (
        "dataset",
        "model",
        "model_version",
        "metadata",
        "module",
        "rho_w20",
        "rho_eg20",
        "temperature_domain_c",
        "mass_bounds",
        "volume_bounds",
        "units",
        "reference_pressure_kpa",
    )

    def __init__(self, dataset: str, module: Any) -> None:
        for attr in _REQUIRED_MODULE_ATTRS:
            if not hasattr(module, attr):
                raise RuntimeDataError(f"{dataset} 内嵌数据模块缺少 {attr}")
        dataset_id = module.DATASET_ID
        version = module.MODEL_VERSION
        if not isinstance(dataset_id, str) or dataset_id != f"egw.{dataset}":
            raise RuntimeDataError(f"{dataset} 内嵌数据模块 DATASET_ID={dataset_id!r} 与数据集不匹配")
        if not isinstance(version, str) or not version:
            raise RuntimeDataError(f"{dataset} 内嵌数据模块 MODEL_VERSION 非法")
        conversion = getattr(module, "CONVERSION", None)
        if not isinstance(conversion, dict):
            raise RuntimeDataError(f"{dataset} 内嵌数据模块缺少 CONVERSION 浓度换算参数")
        try:
            rho_w = float(conversion["rho_w20_c"])
            rho_eg = float(conversion["rho_eg20_c"])
        except (KeyError, TypeError, ValueError) as exc:
            raise RuntimeDataError(f"{dataset} CONVERSION 缺少 rho_w20_c/rho_eg20_c") from exc
        if not (math.isfinite(rho_w) and math.isfinite(rho_eg) and rho_w > 0 and rho_eg > 0):
            raise RuntimeDataError(f"{dataset} CONVERSION 密度必须为有限正数")

        metadata = decode_module(module)
        dataset_info = metadata.get("dataset")
        if not isinstance(dataset_info, dict) or dataset_info.get("id") != dataset_id:
            raise RuntimeDataError(f"{dataset} metadata.dataset.id 与模块 DATASET_ID 不一致")
        if metadata.get("version") != version:
            raise RuntimeDataError(f"{dataset} 内嵌模型版本与 MODEL_VERSION 不一致")
        for ref_key in ("h_reference_c", "s_reference_c"):
            ref_value = metadata.get(ref_key)
            if isinstance(ref_value, bool) or not isinstance(ref_value, (int, float)):
                raise RuntimeDataError(f"{dataset} metadata.{ref_key} 非数值")
            if abs(float(ref_value) - REFERENCE_TEMPERATURE_C) > 1.0:
                raise RuntimeDataError(
                    f"{dataset} metadata.{ref_key}={ref_value} 与原定参考温度 {REFERENCE_TEMPERATURE_C} °C 不符"
                )
        meta_units = metadata.get("units")
        if isinstance(meta_units, dict):
            for name, unit in PROPERTY_UNITS.items():
                if name in meta_units and str(meta_units[name]) != unit:
                    raise RuntimeDataError(f"{dataset} metadata.units[{name!r}] 与契约单位不一致")

        model = Model(
            metadata,
            dataset_id=dataset_id,
            version=version,
            conversion={"rho_w20_c": rho_w, "rho_eg20_c": rho_eg},
        )
        self.dataset = dataset
        self.module = module
        self.model = model
        self.model_version = version
        self.metadata = model.metadata
        self.rho_w20 = rho_w
        self.rho_eg20 = rho_eg
        self.temperature_domain_c = model.temperature_domain_c
        self.mass_bounds = model.mass_bounds
        self.volume_bounds = (
            model.mass_to_volume(self.mass_bounds[0]),
            model.mass_to_volume(self.mass_bounds[1]),
        )
        self.units = PROPERTY_UNITS
        self.reference_pressure_kpa = model.pressure_kpa

    def bind(self, mass: float) -> Any:
        """绑定固定质量分数，返回预编译浓度基函数的求值器。"""
        return self.model.bind(mass)

    def mass_to_volume(self, mass: float) -> float:
        """质量分数（0–1）→ 体积分数（0–1）。"""
        return self.model.mass_to_volume(mass)

    def volume_to_mass(self, volume: float) -> float:
        """体积分数（0–1）→ 质量分数（0–1）。"""
        return self.model.volume_to_mass(volume)


_DATASETS_CACHE: dict[str, Dataset] = {}
_DATASET_LOCK = threading.Lock()


def get_dataset(dataset: str = "tp5") -> Dataset:
    """加载并缓存指定数据集的已校验内核（并发安全、按需导入模型）。"""
    key = normalize_dataset(dataset)
    cached = _DATASETS_CACHE.get(key)
    if cached is not None:
        return cached
    with _DATASET_LOCK:
        cached = _DATASETS_CACHE.get(key)
        if cached is None:
            try:
                module = importlib.import_module(_MODEL_PATHS[key])
                cached = Dataset(key, module)
            except RuntimeDataError:
                raise
            except Exception as exc:
                raise RuntimeDataError(f"{key} 内嵌模型加载失败: {exc}") from exc
            _DATASETS_CACHE[key] = cached
    return cached


def clear_dataset_cache() -> None:
    """清空数据集缓存（测试/热重载用）。"""
    with _DATASET_LOCK:
        _DATASETS_CACHE.clear()


def check_concentration_bounds(
    value: float,
    bounds: tuple[float, float],
    *,
    param: str,
) -> None:
    """浓度超出数据集覆盖范围时抛 ``PropertyOutOfRangeError``。"""
    if value < bounds[0] or value > bounds[1]:
        raise PropertyOutOfRangeError(value, bounds[0], bounds[1], param=param)


__all__ = [
    "DATASETS",
    "Dataset",
    "check_concentration_bounds",
    "clear_dataset_cache",
    "get_dataset",
    "normalize_dataset",
]
