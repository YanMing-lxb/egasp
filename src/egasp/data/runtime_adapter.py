"""内嵌系数模型的共享适配层。

具体模型子类只配置内嵌模型模块与标签；浓度换算、输入校验、相界查询
与求值统一收敛到这里。模型以质量分数与温度为原生坐标，适配层对外
暴露 0–1 体积分数入口。

标量路径（``at`` / ``prop_scalar`` / ``props_scalar`` / ``phase_limits`` /
``mass_fraction`` / ``volume_fraction``）只用 Python 标准库，不导入 numpy；
数组与批量路径（``at_many``）才按需加载 numpy。
"""

from __future__ import annotations

import bisect
import math
from numbers import Real
from types import ModuleType
from typing import TYPE_CHECKING, Any, ClassVar, Final

from egasp.data import _runtime_core as core
from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError, RuntimeDataError
from egasp.validate import TEMP_MAX, TEMP_MIN, check_finite

if TYPE_CHECKING:
    import numpy as np

PROPERTY_NAMES: Final[tuple[str, ...]] = ("rho", "mu", "cp", "k", "h", "s")

# 显热积分起点（与模型 metadata 的 h_reference_c / s_reference_c 对齐）；
# h0/s0 是 25 °C 处随浓度变化的非零基准，不是把 25 °C 的 h/s 置零。
_T0_C = 25.0
_REF_TOL = 1.0
_VOL_MIN = 0.0
_VOL_MAX = 1.0
_NUMPY_HINT = "egasp 的数组/批量接口需要 numpy：请安装 egasp[array] 或 numpy"


def _is_scalar_real(value: object) -> bool:
    """普通实数（int/float/numpy 标量）算标量；bool 与数组不算。"""
    return isinstance(value, Real) and not isinstance(value, bool)


def require_numpy() -> Any:
    """按需导入 numpy；缺失时给出明确的安装提示。"""
    try:
        import numpy as np
    except Exception as exc:  # pragma: no cover - 取决于运行环境
        raise ImportError(_NUMPY_HINT) from exc
    return np


def _finite_metadata_number(value: object, name: str, label: str) -> float:
    """metadata 数值字段必须是有限 int/float（拒绝字符串与布尔）。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} metadata.{name} must be a finite number")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{label} metadata.{name} must be a finite number")
    return number


def _fraction_array(np: Any, value: object, *, name: str, upper: float) -> Any:
    """把公开浓度入口统一成有限、在 [0, upper] 内的 float64 数组。"""
    arr = np.asarray(value, dtype=np.float64)
    if not np.all(np.isfinite(arr)):
        raise InvalidInputError(f"{name}必须是有限数值，得到 {value!r}")
    if np.any(arr < 0.0) or np.any(arr > upper):
        raise PropertyOutOfRangeError(float(np.min(arr) if np.any(arr < 0.0) else np.max(arr)), 0.0, upper, param=name)
    return arr


def _interp_scalar(x: float, xs: tuple[float, ...], ys: tuple[float, ...]) -> float:
    """纯 Python 分段线性插值；与 numpy.interp 一致地传播 NaN 锚点。"""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = bisect.bisect_left(xs, x)
    if xs[i] == x:
        return ys[i]
    x0, x1 = xs[i - 1], xs[i]
    y0, y1 = ys[i - 1], ys[i]
    if math.isnan(y0) or math.isnan(y1):
        return float("nan")
    return y0 + (x - x0) / (x1 - x0) * (y1 - y0)


class RuntimeAdapter:
    """内嵌系数模型的只读适配层，由具体数据源子类绑定模型模块。

    异常口径（适配层）：NaN/Inf 或非法输入抛 ``InvalidInputError``；有限值越界抛
    ``PropertyOutOfRangeError``（同时是 ``ValueError`` 与 ``EGASPError`` 子类）。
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
    def mass_fraction(self, volume_fraction: float | np.ndarray) -> float | np.ndarray:
        """体积分数（0–1）→ 质量分数（0–1）。"""
        if _is_scalar_real(volume_fraction):
            phi = self._fraction_scalar(volume_fraction, name="体积分数", upper=1.0)
            return float(core.mass_fraction(phi, self.rho_w20, self.rho_eg20))
        if isinstance(volume_fraction, (str, bytes)) or volume_fraction is None:
            raise InvalidInputError(f"体积分数必须是有限数值，得到 {volume_fraction!r}")
        np = require_numpy()
        phi = _fraction_array(np, volume_fraction, name="体积分数", upper=1.0)
        mass = core.mass_fraction(phi, self.rho_w20, self.rho_eg20)
        return float(mass) if getattr(mass, "ndim", 0) == 0 else mass

    def volume_fraction(self, mass: float | np.ndarray) -> float | np.ndarray:
        """质量分数（0–1）→ 体积分数（0–1）。"""
        if _is_scalar_real(mass):
            m = self._fraction_scalar(mass, name="质量分数", upper=1.0)
            return float(core.volume_fraction(m, self.rho_w20, self.rho_eg20)) / 100.0
        if isinstance(mass, (str, bytes)) or mass is None:
            raise InvalidInputError(f"质量分数必须是有限数值，得到 {mass!r}")
        np = require_numpy()
        m = _fraction_array(np, mass, name="质量分数", upper=1.0)
        volume = core.volume_fraction(m, self.rho_w20, self.rho_eg20) / 100.0
        return float(volume) if getattr(volume, "ndim", 0) == 0 else volume

    @staticmethod
    def _fraction_scalar(value: float, *, name: str, upper: float) -> float:
        number = float(value)
        if not math.isfinite(number):
            raise InvalidInputError(f"{name}必须是有限数值，得到 {value!r}")
        if number < 0.0 or number > upper:
            raise PropertyOutOfRangeError(number, 0.0, upper, param=name)
        return number

    # -- 输入校验 ---------------------------------------------------------
    def _require_property(self, name: str) -> None:
        if name not in self.property_names:
            raise KeyError(f"unknown property {name!r}; expected one of {self.property_names}")

    @staticmethod
    def _validate_vol(volume_fraction: float) -> float:
        value = float(check_finite(volume_fraction, param="体积分数"))
        if value < _VOL_MIN or value > _VOL_MAX:
            raise PropertyOutOfRangeError(value, _VOL_MIN, _VOL_MAX, param="体积分数")
        return value

    @staticmethod
    def _validate_temp(value: float) -> float:
        temp = float(check_finite(value, param="温度"))
        if temp < TEMP_MIN or temp > TEMP_MAX:
            raise PropertyOutOfRangeError(temp, TEMP_MIN, TEMP_MAX, param="温度")
        return temp

    # -- 相界与求值 -------------------------------------------------------
    def phase_limits(self, volume_fraction: float) -> tuple[float, float]:
        """任意体积分数的物理冻点 / 沸点（线性插值相界锚点，缺测锚点返回 NaN）。"""
        value = self._validate_vol(volume_fraction) * 100.0
        return (
            _interp_scalar(value, self.vol_pct, self.freezing_c),
            _interp_scalar(value, self.vol_pct, self.boiling_c),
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

    def prop_scalar(self, name: str, volume_fraction: float, T: float) -> float:
        """标量快速路径：单点单个物性；相态无效或覆盖外返回 NaN。"""
        self._require_property(name)
        volume = self._validate_vol(volume_fraction)
        temp = self._validate_temp(T)
        mass = float(core.mass_fraction(volume, self.rho_w20, self.rho_eg20))
        return float(self._MODEL_MODULE.evaluate(name, mass, temp))

    def props_scalar(self, volume_fraction: float, T: float) -> dict[str, float]:
        """标量快速路径：单点六物性；相态无效或覆盖外返回 NaN。"""
        volume = self._validate_vol(volume_fraction)
        temp = self._validate_temp(T)
        mass = float(core.mass_fraction(volume, self.rho_w20, self.rho_eg20))
        values = self._MODEL_MODULE.evaluate_props(mass, temp)
        return {name: float(values[name]) for name in self.property_names}

    def at(self, volume_fraction: float, T: float) -> dict[str, float]:
        """任意体积分数的六物性；相态无效或覆盖外返回 NaN。"""
        return self.props_scalar(volume_fraction, T)

    def at_many(self, volume_fraction: float, T: np.ndarray | float) -> dict[str, np.ndarray]:
        """任意体积分数、批量温度的六物性；返回 dict[str, ndarray]。"""
        np = require_numpy()
        volume = self._validate_vol(volume_fraction)
        temp = np.asarray(T, dtype=np.float64)
        if temp.ndim > 1:
            raise InvalidInputError("温度必须是一维数组")
        temp = np.atleast_1d(temp)
        if not np.all(np.isfinite(temp)):
            raise InvalidInputError("温度数组中包含 NaN/Inf")
        if temp.size and (temp.min() < TEMP_MIN or temp.max() > TEMP_MAX):
            outlier = float(temp.min() if temp.min() < TEMP_MIN else temp.max())
            raise PropertyOutOfRangeError(outlier, TEMP_MIN, TEMP_MAX, param="温度")
        mass = float(core.mass_fraction(volume, self.rho_w20, self.rho_eg20))
        values = self._MODEL_MODULE.evaluate_all_many(mass, temp)
        return {name: np.asarray(values[name], dtype=np.float64) for name in self.property_names}
