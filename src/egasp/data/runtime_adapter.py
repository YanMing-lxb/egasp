"""内嵌系数模型的共享适配层。

具体模型子类（``TP5Runtime`` / ``SR1Runtime``）只配置内嵌模型模块路径与标签；
浓度换算、输入校验、相界查询与求值统一收敛到这里。模型以质量分数与温度为
原生坐标，适配层对外暴露 0–1 体积分数入口。

标量路径（``at`` / ``prop_scalar`` / ``props_scalar`` / ``phase_limits`` /
``mass_fraction`` / ``volume_fraction``）只用 Python 标准库，不导入 numpy；
数组与批量路径（``at_many``）才按需加载 numpy。内嵌模型模块在首次访问
``_MODEL_MODULE`` 时才导入，保持 ``import egasp`` 轻量。
"""

from __future__ import annotations

import importlib
import math
from collections.abc import Callable
from types import ModuleType
from typing import TYPE_CHECKING, Any, ClassVar, Final

from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError, RuntimeDataError
from egasp.validate import (
    CONC_MAX,
    CONC_MIN,
    TEMP_MAX,
    TEMP_MIN,
    clamp_or_raise,
    is_scalar_real,
    require_scalar_real,
    validate_temperature_array,
)

if TYPE_CHECKING:
    import numpy as np

PROPERTY_NAMES: Final[tuple[str, ...]] = ("rho", "mu", "cp", "k", "h", "s")

# 显热积分起点（与模型 metadata 的 h_reference_c / s_reference_c 对齐）；
# h0/s0 是 25 °C 处随浓度变化的非零基准，不是把 25 °C 的 h/s 置零。
_T0_C = 25.0
_REF_TOL = 1.0
_NUMPY_HINT = "egasp 的数组/批量接口需要 numpy：请安装 egasp[array] 或 numpy"


def require_numpy() -> Any:
    """按需导入 numpy；缺失时给出明确的安装提示。"""
    try:
        import numpy as np
    except Exception as exc:  # pragma: no cover - 取决于运行环境
        raise ImportError(_NUMPY_HINT) from exc
    return np


def _mass_fraction(phi: Any, rho_w: float, rho_eg: float) -> Any:
    """体积分数（0–1）→ 质量分数（0–1），按 20 °C 端点密度换算。"""
    return phi * rho_eg / (phi * rho_eg + (1.0 - phi) * rho_w)


def _volume_fraction(mass: Any, rho_w: float, rho_eg: float) -> Any:
    """质量分数（0–1）→ 体积分数（0–100 vol%），按 20 °C 端点密度换算。"""
    return 100.0 * mass * rho_w / (rho_eg * (1.0 - mass) + mass * rho_w)


def _finite_metadata_number(value: object, name: str, label: str) -> float:
    """metadata 数值字段必须是有限 int/float（拒绝字符串与布尔）。"""
    message = f"{label} metadata.{name} must be a finite number"
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(message)
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(message)
    return number


def _fraction_array(np: Any, value: object, *, name: str, upper: float) -> Any:
    """把公开浓度入口统一成有限、在 [0, upper] 内的 float64 数组。"""
    raw = np.asarray(value)
    if raw.dtype.kind not in "iuf":
        raise InvalidInputError(f"{name}必须是有限数值，得到 {value!r}")
    arr = raw.astype(np.float64, copy=False)
    if not np.all(np.isfinite(arr)):
        raise InvalidInputError(f"{name}必须是有限数值，得到 {value!r}")
    if np.any(arr < 0.0) or np.any(arr > upper):
        outlier = np.min(arr) if np.any(arr < 0.0) else np.max(arr)
        raise PropertyOutOfRangeError(float(outlier), CONC_MIN, upper, param=name)
    return arr


class _LazyModel(type):
    """延迟导入内嵌模型：首次访问 ``_MODEL_MODULE`` 时才 import，随后缓存为类属性。"""

    def __getattr__(cls, name: str) -> Any:
        if name == "_MODEL_MODULE":
            path = cls._MODEL_MODULE_PATH
            if not path:
                return None
            module = importlib.import_module(path)
            cls._MODEL_MODULE = module
            return module
        raise AttributeError(f"type object {cls.__name__!r} has no attribute {name!r}")


class RuntimeAdapter(metaclass=_LazyModel):
    """内嵌系数模型的只读适配层，由具体数据源子类绑定模型模块路径。

    异常口径（适配层）：NaN/Inf 或非法输入抛 ``InvalidInputError``；有限值越界抛
    ``PropertyOutOfRangeError``（同时是 ``ValueError`` 与 ``EGASPError`` 子类）。
    """

    _MODEL_MODULE_PATH: ClassVar[str | None] = None
    _LABEL: ClassVar[str] = ""
    _DEFAULT_COMPOSITION: ClassVar[tuple[float, float] | None] = None

    if TYPE_CHECKING:
        _MODEL_MODULE: ClassVar[ModuleType | None]

    def __init__(self) -> None:
        # 通过类访问 _MODEL_MODULE，触发 _LazyModel 首次导入并缓存为类属性。
        if type(self)._MODEL_MODULE is None or not self._LABEL:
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
        if not callable(getattr(self._MODEL_MODULE, "phase_limits", None)):
            raise ValueError(f"{self._LABEL} embedded model missing phase_limits()")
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
            self.vol_pct = self._surface_values(surface["vol_pct"], allow_none=False)
            self.mass_pct = self._surface_values(surface["mass_pct"], allow_none=False)
            self.freezing_c = self._surface_values(surface["freezing_c"], allow_none=True)
            self.boiling_c = self._surface_values(surface["boiling_c"], allow_none=True)
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("metadata.phase_surface missing vol_pct/mass_pct/freezing_c/boiling_c") from exc
        n_vol = len(self.vol_pct)
        if n_vol < 2:
            raise ValueError("phase_surface requires at least two anchors")
        for name, values in (
            ("mass_pct", self.mass_pct),
            ("freezing_c", self.freezing_c),
            ("boiling_c", self.boiling_c),
        ):
            if len(values) != n_vol:
                raise ValueError(f"phase_surface.{name} shape mismatch")
        if not all(math.isfinite(v) for v in self.vol_pct) or not all(math.isfinite(v) for v in self.mass_pct):
            raise ValueError("phase_surface concentration anchors must be finite")
        if any(right <= left for left, right in zip(self.vol_pct, self.vol_pct[1:], strict=False)):
            raise ValueError("phase_surface.vol_pct must be strictly increasing")

        self.rho_w20, self.rho_eg20 = self._composition(model)
        reference_h = _finite_metadata_number(model.get("h_reference_c"), "h_reference_c", self._LABEL)
        reference_s = _finite_metadata_number(model.get("s_reference_c"), "s_reference_c", self._LABEL)
        if abs(reference_h - _T0_C) > _REF_TOL:
            raise ValueError(f"{self._LABEL} requires h_reference_c = {_T0_C}")
        if abs(reference_s - _T0_C) > _REF_TOL:
            raise ValueError(f"{self._LABEL} requires s_reference_c = {_T0_C}")

    @staticmethod
    def _surface_values(values: Any, *, allow_none: bool) -> tuple[float, ...]:
        """phase_surface 数组统一成 float 元组；允许 null 锚点（转 NaN）。"""
        out: list[float] = []
        for value in values:
            if value is None:
                if not allow_none:
                    raise ValueError("phase_surface anchor must not be null")
                out.append(float("nan"))
            else:
                out.append(float(value))
        return tuple(out)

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
    def _convert_fraction(
        self,
        value: float | np.ndarray,
        converter: Callable[[Any, float, float], Any],
        *,
        name: str,
        divisor: float = 1.0,
    ) -> float | np.ndarray:
        """标量/数组统一入口：校验 [0, 1] 分数后按 converter 换算并缩放。"""
        if is_scalar_real(value):
            number = self._fraction_scalar(value, name=name, upper=1.0)
            return float(converter(number, self.rho_w20, self.rho_eg20)) / divisor
        if isinstance(value, (bool, str, bytes)) or value is None:
            raise InvalidInputError(f"{name}必须是有限数值，得到 {value!r}")
        np = require_numpy()
        arr = _fraction_array(np, value, name=name, upper=1.0)
        result = converter(arr, self.rho_w20, self.rho_eg20) / divisor
        return float(result) if getattr(result, "ndim", 0) == 0 else result

    def mass_fraction(self, volume_fraction: float | np.ndarray) -> float | np.ndarray:
        """体积分数（0–1）→ 质量分数（0–1）。"""
        return self._convert_fraction(volume_fraction, _mass_fraction, name="体积分数")

    def volume_fraction(self, mass: float | np.ndarray) -> float | np.ndarray:
        """质量分数（0–1）→ 体积分数（0–1）。"""
        return self._convert_fraction(mass, _volume_fraction, name="质量分数", divisor=100.0)

    @staticmethod
    def _fraction_scalar(value: float, *, name: str, upper: float) -> float:
        return clamp_or_raise(require_scalar_real(value, param=name), CONC_MIN, upper, param=name)

    # -- 输入校验 ---------------------------------------------------------
    def _require_property(self, name: str) -> None:
        if not isinstance(name, str) or name not in self.property_names:
            raise InvalidInputError(
                f"未知物性 {name!r}；可选值: {'/'.join(self.property_names)}",
                value=name,
            )

    @staticmethod
    def _validate_vol(volume_fraction: float) -> float:
        return clamp_or_raise(
            require_scalar_real(volume_fraction, param="体积分数"), CONC_MIN, CONC_MAX, param="体积分数"
        )

    @staticmethod
    def _validate_temp(value: float) -> float:
        return clamp_or_raise(require_scalar_real(value, param="温度"), TEMP_MIN, TEMP_MAX, param="温度")

    # -- 相界与求值 -------------------------------------------------------
    def phase_limits(self, volume_fraction: float) -> tuple[float, float]:
        """任意体积分数的物理冻点 / 沸点（转调内嵌模型 phase_limits，与求值同口径）。"""
        volume = self._validate_vol(volume_fraction)
        mass = float(_mass_fraction(volume, self.rho_w20, self.rho_eg20))
        freezing, boiling = self._MODEL_MODULE.phase_limits(mass)
        return float(freezing), float(boiling)

    def phase(self, volume_fraction: float, T: float) -> str:
        """返回 single_phase / phase_invalid。"""
        temp = self._validate_temp(T)
        freezing, boiling = self.phase_limits(volume_fraction)
        if not (math.isfinite(freezing) and math.isfinite(boiling)):
            return "phase_invalid"
        return "single_phase" if freezing - 1e-9 <= temp <= boiling + 1e-9 else "phase_invalid"

    def _prepare_scalar(self, volume_fraction: float, T: float) -> tuple[float, float]:
        """校验体积分数与温度并换算质量分数，返回 (质量分数, 温度)。"""
        volume = self._validate_vol(volume_fraction)
        temp = self._validate_temp(T)
        return float(_mass_fraction(volume, self.rho_w20, self.rho_eg20)), temp

    def prop_scalar(self, name: str, volume_fraction: float, T: float) -> float:
        """标量快速路径：单点单个物性；相态无效或覆盖外返回 NaN。"""
        self._require_property(name)
        mass, temp = self._prepare_scalar(volume_fraction, T)
        return float(self._MODEL_MODULE.evaluate(name, mass, temp))

    def props_scalar(self, volume_fraction: float, T: float) -> dict[str, float]:
        """标量快速路径：单点六物性；相态无效或覆盖外返回 NaN。"""
        mass, temp = self._prepare_scalar(volume_fraction, T)
        values = self._MODEL_MODULE.evaluate_props(mass, temp)
        return {name: float(values[name]) for name in self.property_names}

    def phase_and_props_scalar(self, volume_fraction: float, T: float) -> tuple[float, float, dict[str, float]]:
        """一次校验与换算同时求相界和六物性，返回 ``(freezing_c, boiling_c, values)``。"""
        mass, temp = self._prepare_scalar(volume_fraction, T)
        freezing, boiling = self._MODEL_MODULE.phase_limits(mass)
        values = self._MODEL_MODULE.evaluate_props(mass, temp)
        return float(freezing), float(boiling), values

    def at(self, volume_fraction: float, T: float) -> dict[str, float]:
        """任意体积分数的六物性；相态无效或覆盖外返回 NaN。"""
        return self.props_scalar(volume_fraction, T)

    def at_many(self, volume_fraction: float, T: np.ndarray | float) -> dict[str, np.ndarray]:
        """任意体积分数、批量温度的六物性；返回 dict[str, ndarray]。"""
        np = require_numpy()
        volume = self._validate_vol(volume_fraction)
        raw = np.asarray(T)
        if raw.dtype.kind not in "iuf":
            raise InvalidInputError(f"温度必须是实数或实数数组，得到 {T!r}", value=T)
        temp = raw.astype(np.float64, copy=False)
        if temp.ndim > 1:
            raise InvalidInputError("温度必须是一维数组")
        temp = validate_temperature_array(np.atleast_1d(temp))
        mass = float(_mass_fraction(volume, self.rho_w20, self.rho_eg20))
        values = self._MODEL_MODULE.evaluate_all_many(mass, temp)
        return {name: np.asarray(values[name], dtype=np.float64) for name in self.property_names}


class TP5Runtime(RuntimeAdapter):
    """EGW-TP5 连续系数模型适配层（0–100 vol%，-50–125 °C）。

    TP5 内嵌元数据不带 ``composition``，端点密度由 ``_DEFAULT_COMPOSITION`` 提供。
    """

    _MODEL_MODULE_PATH = "egasp.data._egw_tp5"
    _LABEL = "EGW-TP5 0.1.16"
    _DEFAULT_COMPOSITION = (998.4004207139702, 1113.5904476903281)


class SR1Runtime(RuntimeAdapter):
    """EGW-SR1 连续系数模型适配层（10–90 vol% 覆盖，表外为 NaN）。"""

    _MODEL_MODULE_PATH = "egasp.data._egw_sr1"
    _LABEL = "EGW-SR1 0.1.5"


__all__ = ["PROPERTY_NAMES", "RuntimeAdapter", "SR1Runtime", "TP5Runtime", "require_numpy"]
