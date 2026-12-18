"""内嵌系数模型的共享适配层。

具体模型子类只配置内嵌模型模块与标签；浓度换算、输入校验、相界查询
与批量求值统一收敛到这里。模型以质量分数与温度为原生坐标，适配层对外
暴露 0–1 体积分数入口。
"""

from __future__ import annotations

import math
from types import ModuleType
from typing import Any, ClassVar, Final

import numpy as np

from egasp.data import _runtime_core as core
from egasp.exceptions import InvalidInputError, RuntimeDataError
from egasp.validate import TEMP_MAX, TEMP_MIN, check_finite

PROPERTY_NAMES: Final[tuple[str, ...]] = ("rho", "mu", "cp", "k", "h", "s")

# 环境基准参考温度（与模型 metadata 的 h_reference_c / s_reference_c 对齐）。
_T0_C = 25.0
_REF_TOL = 1.0
_VOL_MIN = 0.0
_VOL_MAX = 1.0


def _finite_metadata_number(value: object, name: str, label: str) -> float:
    """metadata 数值字段必须是有限 int/float（拒绝字符串与布尔）。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} metadata.{name} must be a finite number")
    number = float(value)
    if not math.isfinite(number):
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
    """内嵌系数模型的只读适配层，由具体数据源子类绑定模型模块。

    异常口径（适配层）：NaN/Inf 输入抛 ``InvalidInputError``；有限值越界抛
    裸 ``ValueError``。上层 ``EGASP`` / CLI 入口把越界归一为
    ``PropertyOutOfRangeError``，两层不要混作同一类型捕获。
    """

    _MODEL_MODULE: ClassVar[ModuleType | None] = None
    _LABEL: ClassVar[str] = ""
    _DEFAULT_COMPOSITION: ClassVar[tuple[float, float] | None] = None

    def __init__(self) -> None:
        if self._MODEL_MODULE is None or not self._LABEL:
            raise RuntimeDataError("RuntimeAdapter 子类未绑定内嵌模型模块")
        try:
            model = self._MODEL_MODULE._load_embedded()  # noqa: SLF001 - 同包内嵌模型入口
            self._init_model(model)
        except RuntimeDataError:
            raise
        except Exception as exc:
            raise RuntimeDataError(f"{self._LABEL} 内嵌模型损坏或契约不符: {exc}") from exc

    def _init_model(self, model: dict[str, Any]) -> None:
        if not isinstance(model, dict):
            raise ValueError("embedded model must be a dict")
        self._model = model
        self.metadata = model
        self.property_names = PROPERTY_NAMES
        self.model_version = str(model.get("version", ""))
        if not self.model_version:
            raise ValueError("metadata.version must be a non-empty string")
        dataset = model.get("dataset")
        if not isinstance(dataset, dict) or not str(dataset.get("id", "")):
            raise ValueError("metadata.dataset.id must be a non-empty string")

        properties = model.get("properties")
        if not isinstance(properties, dict):
            raise ValueError("metadata.properties must be a mapping")
        missing = [name for name in self.property_names if name not in properties]
        if missing:
            raise ValueError(f"metadata.properties missing {missing}")

        surface = model.get("phase_surface")
        if not isinstance(surface, dict):
            raise ValueError("metadata.phase_surface must be a mapping")
        try:
            self.vol_pct = np.asarray(surface["vol_pct"], dtype=np.float64)
            self.mass_pct = np.asarray(surface["mass_pct"], dtype=np.float64)
            self.freezing_c = self._surface_values(surface["freezing_c"])
            self.boiling_c = self._surface_values(surface["boiling_c"])
        except (KeyError, TypeError) as exc:
            raise ValueError("metadata.phase_surface missing vol_pct/mass_pct/freezing_c/boiling_c") from exc
        n_vol = len(self.vol_pct)
        if n_vol < 2:
            raise ValueError("phase_surface requires at least two anchors")
        for name, arr in (
            ("mass_pct", self.mass_pct),
            ("freezing_c", self.freezing_c),
            ("boiling_c", self.boiling_c),
        ):
            if arr.shape != (n_vol,):
                raise ValueError(f"phase_surface.{name} shape mismatch")
        if not np.all(np.isfinite(self.vol_pct)) or not np.all(np.isfinite(self.mass_pct)):
            raise ValueError("phase_surface concentration anchors must be finite")
        if not np.all(np.diff(self.vol_pct) > 0):
            raise ValueError("phase_surface.vol_pct must be strictly increasing")

        self.rho_w20, self.rho_eg20 = self._composition(model)
        reference_h = _finite_metadata_number(model.get("h_reference_c"), "h_reference_c", self._LABEL)
        reference_s = _finite_metadata_number(model.get("s_reference_c"), "s_reference_c", self._LABEL)
        if abs(reference_h - _T0_C) > _REF_TOL:
            raise ValueError(f"{self._LABEL} requires h_reference_c = {_T0_C}")
        if abs(reference_s - _T0_C) > _REF_TOL:
            raise ValueError(f"{self._LABEL} requires s_reference_c = {_T0_C}")

    @staticmethod
    def _surface_values(values: Any) -> np.ndarray:
        """phase_surface 数组允许 null 锚点，统一转成 NaN 的 float64 数组。"""
        return np.asarray([np.nan if v is None else float(v) for v in values], dtype=np.float64)

    def _composition(self, model: dict[str, Any]) -> tuple[float, float]:
        composition = model.get("composition")
        if isinstance(composition, dict):
            rho_w = _finite_metadata_number(composition.get("rho_w20_c"), "composition.rho_w20_c", self._LABEL)
            rho_eg = _finite_metadata_number(composition.get("rho_eg20_c"), "composition.rho_eg20_c", self._LABEL)
        elif self._DEFAULT_COMPOSITION is not None:
            rho_w, rho_eg = (float(x) for x in self._DEFAULT_COMPOSITION)
        else:
            raise ValueError("metadata.composition missing rho_w20_c/rho_eg20_c")
        if min(rho_w, rho_eg) <= 0.0:
            raise ValueError("composition densities must be positive")
        return rho_w, rho_eg

    # -- 浓度换算 ---------------------------------------------------------
    def mass_fraction(self, volume_fraction: float | np.ndarray) -> float | np.ndarray:
        """体积分数（0–1）→ 质量分数（0–1）。"""
        phi = _fraction_array(volume_fraction, name="体积分数", upper=1.0)
        mass = core.mass_fraction(phi, self.rho_w20, self.rho_eg20)
        return float(mass) if np.ndim(mass) == 0 else mass

    def volume_fraction(self, mass: float | np.ndarray) -> float | np.ndarray:
        """质量分数（0–1）→ 体积分数（0–1）。"""
        m = _fraction_array(mass, name="质量分数", upper=1.0)
        volume = core.volume_fraction(m, self.rho_w20, self.rho_eg20) / 100.0
        return float(volume) if np.ndim(volume) == 0 else volume

    # -- 输入校验 ---------------------------------------------------------
    def _require_property(self, name: str) -> None:
        if name not in self.property_names:
            raise KeyError(f"unknown property {name!r}; expected one of {self.property_names}")

    @staticmethod
    def _validate_vol(volume_fraction: float) -> float:
        value = float(check_finite(volume_fraction, param="体积分数"))
        if value < _VOL_MIN or value > _VOL_MAX:
            raise ValueError(f"volume_fraction {value} outside [{_VOL_MIN}, {_VOL_MAX}]")
        return value

    @staticmethod
    def _validate_temp(value: float) -> float:
        temp = float(check_finite(value, param="温度"))
        if temp < TEMP_MIN or temp > TEMP_MAX:
            raise ValueError(f"T {temp} outside [{TEMP_MIN}, {TEMP_MAX}]")
        return temp

    # -- 相界与求值 -------------------------------------------------------
    def phase_limits(self, volume_fraction: float) -> tuple[float, float]:
        """任意体积分数的物理冻点 / 沸点（线性插值相界锚点，缺测锚点返回 NaN）。"""
        value = self._validate_vol(volume_fraction) * 100.0
        return (
            float(np.interp(value, self.vol_pct, self.freezing_c)),
            float(np.interp(value, self.vol_pct, self.boiling_c)),
        )

    def phase(self, volume_fraction: float, T: float) -> str:
        """返回 single_phase / phase_invalid。"""
        temp = self._validate_temp(T)
        freezing, boiling = self.phase_limits(volume_fraction)
        if not (math.isfinite(freezing) and math.isfinite(boiling)):
            return "phase_invalid"
        if temp < freezing - 1e-9 or temp > boiling + 1e-9:
            return "phase_invalid"
        return "single_phase"

    def at(self, volume_fraction: float, T: float) -> dict[str, float]:
        """任意体积分数的六物性；相态无效或覆盖外返回 NaN。"""
        values = self.at_many(volume_fraction, np.array([T], dtype=np.float64))
        return {name: float(values[name][0]) for name in self.property_names}

    def at_many(self, volume_fraction: float, T: np.ndarray | float) -> dict[str, np.ndarray]:
        """任意体积分数、批量温度的六物性；返回 dict[str, ndarray]。"""
        volume = self._validate_vol(volume_fraction)
        temp = np.asarray(T, dtype=np.float64)
        if temp.ndim > 1:
            raise InvalidInputError("温度必须是一维数组")
        temp = np.atleast_1d(temp)
        if not np.all(np.isfinite(temp)):
            raise InvalidInputError("温度数组中包含 NaN/Inf")
        if temp.size and (temp.min() < TEMP_MIN or temp.max() > TEMP_MAX):
            raise ValueError(f"T outside [{TEMP_MIN}, {TEMP_MAX}]")
        mass = float(self.mass_fraction(volume))
        values = self._MODEL_MODULE.evaluate_all_many(mass, temp)
        return {name: np.asarray(values[name], dtype=np.float64) for name in self.property_names}
