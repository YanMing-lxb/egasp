"""内嵌数据模块的内核加载与契约校验。

本模块只在首次构造 ``Mixture`` 时按需导入对应内嵌模型，保持 ``import egasp``
轻量（不导入 numpy / rich / 内嵌模型）。加载时把生成模块声明的物性顺序、
版本、单位、参考态与浓度换算参数逐项校验；契约不符抛 ``RuntimeDataError``。
"""

from __future__ import annotations

import importlib
import math
import threading
from typing import Any

from egasp._contract import (
    PROPERTY_INDEX,
    PROPERTY_NAMES,
    REFERENCE_TEMPERATURE_C,
)
from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError, RuntimeDataError

DATASETS = ("tp5", "sr1")
_MODEL_PATHS = {
    "tp5": "egasp.data._egw_tp5",
    "sr1": "egasp.data._egw_sr1",
}
_REQUIRED_CALLS = (
    "evaluate_prop_scalar",
    "evaluate_prop_many",
    "evaluate_props_scalar",
    "evaluate_props_many",
    "evaluate_rows_scalar",
    "evaluate_rows_many",
    "phase_limits",
    "valid_range",
)
_REQUIRED_METADATA = (
    "version",
    "dataset",
    "properties",
    "phase_surface",
    "validity",
    "h_reference_c",
    "s_reference_c",
)


def normalize_dataset(dataset: str = "tp5") -> str:
    """校验数据集名；仅接受 ``tp5`` / ``sr1``。"""
    if not isinstance(dataset, str):
        raise InvalidInputError(f"无效数据集 {dataset!r}，可选值: tp5/sr1", value=dataset)
    key = dataset.strip().lower()
    if key not in _MODEL_PATHS:
        raise InvalidInputError(f"无效数据集 {dataset!r}，可选值: tp5/sr1", value=dataset)
    return key


class Kernel:
    """已校验的内嵌模型内核；``Mixture`` 直接持有并调用 ``module`` 求值函数。"""

    __slots__ = (
        "dataset",
        "module",
        "model_version",
        "metadata",
        "rho_w20",
        "rho_eg20",
        "temperature_domain_c",
        "mass_bounds",
        "volume_bounds",
    )

    def __init__(self, dataset: str, module: Any) -> None:
        self.dataset = dataset
        self.module = module
        names = getattr(module, "PROPERTY_NAMES", None)
        if tuple(names or ()) != PROPERTY_NAMES:
            raise RuntimeDataError(
                f"{dataset} 内嵌模型 PROPERTY_NAMES={names!r} 与 egasp 契约 {PROPERTY_NAMES!r} 不一致"
            )
        index = getattr(module, "PROPERTY_INDEX", None)
        if not isinstance(index, dict) or index != PROPERTY_INDEX:
            raise RuntimeDataError(f"{dataset} 内嵌模型 PROPERTY_INDEX={index!r} 与 egasp 契约不一致")
        units = getattr(module, "UNITS", None)
        if not isinstance(units, dict) or any(name not in units for name in PROPERTY_NAMES):
            raise RuntimeDataError(f"{dataset} 内嵌模型 UNITS 缺少六物性单位")
        for attr in _REQUIRED_CALLS:
            if not callable(getattr(module, attr, None)):
                raise RuntimeDataError(f"{dataset} 内嵌模型缺少公开函数 {attr}()")

        metadata_fn = getattr(module, "metadata", None)
        if not callable(metadata_fn):
            raise RuntimeDataError(f"{dataset} 内嵌模型缺少 metadata()")
        metadata = metadata_fn()
        if not isinstance(metadata, dict):
            raise RuntimeDataError(f"{dataset} 内嵌模型 metadata() 必须返回 dict")
        missing = [key for key in _REQUIRED_METADATA if key not in metadata]
        if missing:
            raise RuntimeDataError(f"{dataset} 内嵌模型 metadata 缺少字段 {missing}")
        version = str(getattr(module, "MODEL_VERSION", "") or "")
        if not version:
            version = str(metadata.get("version", ""))
        if not version or version != str(metadata.get("version", "")):
            raise RuntimeDataError(f"{dataset} 内嵌模型版本与 metadata.version 不一致")
        dataset_info = metadata.get("dataset")
        if not isinstance(dataset_info, dict) or not dataset_info.get("id"):
            raise RuntimeDataError(f"{dataset} metadata.dataset.id 缺失")
        if getattr(module, "DATASET_ID", None) != dataset_info.get("id"):
            raise RuntimeDataError(f"{dataset} DATASET_ID 与 metadata.dataset.id 不一致")
        properties = metadata.get("properties")
        if not isinstance(properties, dict) or any(name not in properties for name in PROPERTY_NAMES):
            raise RuntimeDataError(f"{dataset} metadata.properties 缺少六物性系数")
        for ref_key in ("h_reference_c", "s_reference_c"):
            ref_value = metadata.get(ref_key)
            if isinstance(ref_value, bool) or not isinstance(ref_value, (int, float)):
                raise RuntimeDataError(f"{dataset} metadata.{ref_key} 非数值")
            if abs(float(ref_value) - REFERENCE_TEMPERATURE_C) > 1.0:
                raise RuntimeDataError(
                    f"{dataset} metadata.{ref_key}={ref_value} 与原定参考温度 {REFERENCE_TEMPERATURE_C} °C 不符"
                )
        surface = metadata.get("phase_surface")
        if not isinstance(surface, dict):
            raise RuntimeDataError(f"{dataset} metadata.phase_surface 缺失")
        validity = metadata.get("validity")
        domain = validity.get("domain") if isinstance(validity, dict) else None
        if not isinstance(domain, dict):
            raise RuntimeDataError(f"{dataset} metadata.validity.domain 缺失")
        temp_domain = domain.get("temperature_c")
        if (
            not isinstance(temp_domain, (list, tuple))
            or len(temp_domain) != 2
            or not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in temp_domain)
        ):
            raise RuntimeDataError(f"{dataset} metadata.validity.domain.temperature_c 非法")
        self.temperature_domain_c = (float(temp_domain[0]), float(temp_domain[1]))
        mass_domain = domain.get("mass_fraction")
        if mass_domain is None:
            mass_bounds = (0.0, 1.0)
        else:
            if (
                not isinstance(mass_domain, (list, tuple))
                or len(mass_domain) != 2
                or not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in mass_domain)
            ):
                raise RuntimeDataError(f"{dataset} metadata.validity.domain.mass_fraction 非法")
            mass_bounds = (float(mass_domain[0]), float(mass_domain[1]))
        if not (0.0 <= mass_bounds[0] < mass_bounds[1] <= 1.0):
            raise RuntimeDataError(f"{dataset} 质量分数覆盖范围非法: {mass_bounds}")
        self.mass_bounds = mass_bounds

        conversion = getattr(module, "CONVERSION", None)
        if not isinstance(conversion, dict):
            raise RuntimeDataError(f"{dataset} 内嵌模型缺少 CONVERSION 浓度换算参数")
        try:
            rho_w = float(conversion["rho_w20_c"])
            rho_eg = float(conversion["rho_eg20_c"])
        except (KeyError, TypeError, ValueError) as exc:
            raise RuntimeDataError(f"{dataset} CONVERSION 缺少 rho_w20_c/rho_eg20_c") from exc
        if not (math.isfinite(rho_w) and math.isfinite(rho_eg) and rho_w > 0 and rho_eg > 0):
            raise RuntimeDataError(f"{dataset} CONVERSION 密度必须为有限正数")
        self.rho_w20 = rho_w
        self.rho_eg20 = rho_eg
        self.volume_bounds = (
            self.mass_to_volume(mass_bounds[0]),
            self.mass_to_volume(mass_bounds[1]),
        )
        self.model_version = version
        self.metadata = metadata

    def mass_to_volume(self, mass: float) -> float:
        """质量分数（0–1）→ 体积分数（0–1）。"""
        return mass * self.rho_w20 / (self.rho_eg20 * (1.0 - mass) + mass * self.rho_w20)

    def volume_to_mass(self, volume: float) -> float:
        """体积分数（0–1）→ 质量分数（0–1）。"""
        return volume * self.rho_eg20 / (volume * self.rho_eg20 + (1.0 - volume) * self.rho_w20)


_KERNELS: dict[str, Kernel] = {}
_KERNEL_LOCK = threading.Lock()


def get_kernel(dataset: str = "tp5") -> Kernel:
    """加载并缓存指定数据集的已校验内核（并发安全、按需导入模型）。"""
    key = normalize_dataset(dataset)
    kernel = _KERNELS.get(key)
    if kernel is not None:
        return kernel
    with _KERNEL_LOCK:
        kernel = _KERNELS.get(key)
        if kernel is None:
            try:
                module = importlib.import_module(_MODEL_PATHS[key])
                kernel = Kernel(key, module)
            except RuntimeDataError:
                raise
            except Exception as exc:
                raise RuntimeDataError(f"{key} 内嵌模型加载失败: {exc}") from exc
            _KERNELS[key] = kernel
    return kernel


def clear_kernel_cache() -> None:
    """清空内核缓存（测试/热重载用）。"""
    with _KERNEL_LOCK:
        _KERNELS.clear()


def check_concentration_bounds(
    value: float,
    bounds: tuple[float, float],
    *,
    param: str,
) -> None:
    """浓度超出数据集覆盖范围时抛 ``PropertyOutOfRangeError``。"""
    if value < bounds[0] or value > bounds[1]:
        raise PropertyOutOfRangeError(value, bounds[0], bounds[1], param=param)


__all__ = ["DATASETS", "Kernel", "clear_kernel_cache", "get_kernel", "normalize_dataset"]
