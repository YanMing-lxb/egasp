"""内嵌系数数据的解码与求值内核。

该模块是 egasp 唯一的模型求值实现：数据模块只保存混淆后的系数包与契约
声明，解码、Chebyshev/幂基求值、相界插值与覆盖判定均由这里完成。内核按
``Mixture`` 的固定浓度生成轻量绑定对象，预先吸收浓度维度，使标量查询只需
一维基函数点乘；数组路径按需借用 numpy 并复用同一次基函数计算。
"""

from __future__ import annotations

import base64
import hashlib
import json
import math
import struct
import zlib
from bisect import bisect_left
from types import MappingProxyType
from typing import Any

from egasp._properties import PROPERTY_NAMES
from egasp.exceptions import RuntimeDataError

_MAGIC = b"EGWEMB01"
_VOL_EPS = 1e-9
_VOL_SNAP = 1e-3
_EMBED_KEY_SUFFIX = "|embed-v1"
_NUMPY_HINT = "egasp 的数组/批量接口需要 numpy：请安装 egasp[array] 或 numpy"

_SPEC_CHEB = 0
_SPEC_RECIP = 1
_SPEC_POW = 2

_BASIS_CHEB = 0
_BASIS_RECIP = 1
_BASIS_POW = 2


_NP: Any = None
_CHEB_K_CACHE: dict[int, Any] = {}


def _require_numpy() -> Any:
    """按需导入并缓存 numpy；确保 ``import egasp`` 不会提前加载 numpy。"""
    global _NP
    if _NP is None:
        try:
            import numpy as np
        except Exception as exc:  # pragma: no cover - 取决于运行环境
            raise ImportError(_NUMPY_HINT) from exc
        _NP = np
    return _NP


def freeze(value: Any) -> Any:
    """递归冻结元数据：dict → MappingProxyType，list → tuple。"""
    if isinstance(value, dict):
        return MappingProxyType({str(key): freeze(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(freeze(item) for item in value)
    return value


def _keystream_xor(data: bytes, key_prefix: str, idx: int) -> bytes:
    seed = hashlib.sha256(key_prefix.encode("utf-8") + idx.to_bytes(2, "little")).digest()
    out = bytearray(len(data))
    pos = 0
    counter = 0
    while pos < len(data):
        block = hashlib.sha256(seed + counter.to_bytes(4, "little")).digest()
        for j in range(min(32, len(data) - pos)):
            out[pos + j] = data[pos + j] ^ block[j]
        pos += 32
        counter += 1
    return bytes(out)


def _permutation(n: int, seed: str) -> list[int]:
    base = hashlib.sha256(seed.encode("utf-8")).digest()
    keys = [(hashlib.sha256(base + i.to_bytes(4, "little")).digest(), i) for i in range(n)]
    keys.sort()
    return [i for _key, i in keys]


def _word_mask(seed: str, k: int) -> int:
    digest = hashlib.sha256(seed.encode("utf-8") + k.to_bytes(4, "little")).digest()
    return int.from_bytes(digest[:8], "little")


def decode_module(module: Any) -> dict[str, Any]:
    """校验并解码纯数据模块，返回原始模型元数据（含系数列表）。"""
    dataset_id = getattr(module, "DATASET_ID", None)
    version = getattr(module, "MODEL_VERSION", None)
    key_prefix = getattr(module, "_KEY_PREFIX", None)
    digest = getattr(module, "_DIGEST", None)
    parts = getattr(module, "_PARTS", None)
    if not isinstance(dataset_id, str) or not dataset_id:
        raise RuntimeDataError("内嵌数据模块缺少 DATASET_ID")
    if not isinstance(version, str) or not version:
        raise RuntimeDataError(f"{dataset_id} 内嵌数据模块缺少 MODEL_VERSION")
    if key_prefix != f"{dataset_id}|{version}{_EMBED_KEY_SUFFIX}":
        raise RuntimeDataError(f"{dataset_id} 内嵌数据模块 KEY_PREFIX 与数据集/版本不一致")
    if not isinstance(digest, str) or len(digest) != 64:
        raise RuntimeDataError(f"{dataset_id} 内嵌数据模块缺少合法 SHA-256 摘要")
    if not isinstance(parts, (tuple, list)) or not parts:
        raise RuntimeDataError(f"{dataset_id} 内嵌数据模块缺少系数分片")
    try:
        raw = b"".join(_keystream_xor(base64.b85decode(part), key_prefix, idx) for idx, part in enumerate(parts))
        container = zlib.decompress(raw)
    except Exception as exc:
        raise RuntimeDataError(f"{dataset_id} 内嵌系数解压失败: {exc}") from exc
    if hashlib.sha256(container).hexdigest() != digest:
        raise RuntimeDataError(f"{dataset_id} 内嵌系数完整性校验失败")
    if container[:8] != _MAGIC:
        raise RuntimeDataError(f"{dataset_id} 内嵌系数容器头不匹配")
    meta_len = struct.unpack_from("<I", container, 8)[0]
    try:
        meta = json.loads(container[12 : 12 + meta_len].decode("utf-8"))
    except Exception as exc:
        raise RuntimeDataError(f"{dataset_id} 内嵌元数据解析失败: {exc}") from exc
    if not isinstance(meta, dict):
        raise RuntimeDataError(f"{dataset_id} 内嵌元数据必须为对象")
    coef_data = container[12 + meta_len :]
    pos = 0
    properties = meta.get("properties")
    if not isinstance(properties, dict):
        raise RuntimeDataError(f"{dataset_id} 内嵌元数据缺少 properties")
    for prop, spec in properties.items():
        if not isinstance(spec, dict):
            raise RuntimeDataError(f"{dataset_id} 物性 {prop} 规格非法")
        n = struct.unpack_from("<I", coef_data, pos)[0]
        pos += 4
        block = coef_data[pos : pos + n * 8]
        if len(block) != n * 8:
            raise RuntimeDataError(f"{dataset_id} 物性 {prop} 系数长度不足")
        pos += n * 8
        order = _permutation(n, f"{dataset_id}|{version}|{prop}|perm")
        mask_seed = f"{dataset_id}|{version}|{prop}|mask"
        values = [0.0] * n
        for k in range(n):
            word = int.from_bytes(block[k * 8 : (k + 1) * 8], "little") ^ _word_mask(mask_seed, k)
            values[order[k]] = struct.unpack("<d", word.to_bytes(8, "little"))[0]
        spec["coefficients"] = values
    if pos != len(coef_data):
        raise RuntimeDataError(f"{dataset_id} 内嵌系数容器存在尾随字节")
    if meta.get("version") != version:
        raise RuntimeDataError(f"{dataset_id} 元数据版本与模块声明不一致")
    return meta


class _Spec:
    """单个物性的预编译标量计划。"""

    __slots__ = ("exp", "mode", "name", "rows", "t_max", "t_min", "x_mode", "y_deg")

    def __init__(self, name: str, spec: dict[str, Any]) -> None:
        kind = spec.get("kind")
        try:
            dw = int(spec["degree_w"])
            dt = int(spec["degree_t"])
        except (KeyError, TypeError, ValueError) as exc:
            raise RuntimeDataError(f"物性 {name} 的阶数非法") from exc
        coef = spec.get("coefficients")
        expected = (dw + 1) * (dt + 1)
        if not isinstance(coef, list) or len(coef) != expected:
            raise RuntimeDataError(f"物性 {name} 系数数量与阶数不匹配")
        width = dt + 1
        rows: list[tuple[float, ...]] = []
        try:
            for i in range(dw + 1):
                start = i * width
                rows.append(tuple(float(x) for x in coef[start : start + width]))
            t_min = float(spec.get("t_min_c", -50.0))
            t_max = float(spec.get("t_max_c", 125.0))
        except (TypeError, ValueError) as exc:
            raise RuntimeDataError(f"物性 {name} 系数或温区非法") from exc
        if kind in ("cheb_linear", "cheb_log", "global_cheb"):
            self.mode = _SPEC_CHEB
            self.x_mode = _BASIS_CHEB
            self.exp = kind != "cheb_linear"
        elif kind == "log_cheb_reciprocal":
            self.mode = _SPEC_RECIP
            self.x_mode = _BASIS_CHEB
            self.exp = True
        elif kind == "global":
            transform = spec.get("transform")
            if transform in (None, "identity"):
                self.exp = False
            elif transform == "log":
                self.exp = True
            else:
                raise RuntimeDataError(f"物性 {name} 不支持的 transform: {transform!r}")
            self.mode = _SPEC_POW
            self.x_mode = _BASIS_POW
        else:
            raise RuntimeDataError(f"物性 {name} 不支持的模型类型: {kind!r}")
        self.name = name
        self.y_deg = dt
        self.t_min = t_min
        self.t_max = t_max
        self.rows = tuple(rows)


def _cheb_basis_scalar(x: float, n: int) -> tuple[float, ...]:
    if n <= 0:
        return (1.0,)
    out = [1.0, x]
    two_x = 2.0 * x
    for k in range(2, n + 1):
        out.append(two_x * out[k - 1] - out[k - 2])
    return tuple(out)


def _pow_basis_scalar(x: float, n: int) -> tuple[float, ...]:
    out = [1.0]
    for _ in range(n):
        out.append(out[-1] * x)
    return tuple(out)


def _cheb_basis_np(x: Any, n: int) -> Any:
    np = _require_numpy()
    if x.size <= 64:
        # 小批量用三角形恒等式展开；比递推少大量 Python 循环，数值误差仍为机器精度量级。
        k = _CHEB_K_CACHE.get(n)
        if k is None:
            k = np.arange(n + 1, dtype=np.float64)[:, None]
            _CHEB_K_CACHE[n] = k
        theta = np.arccos(np.clip(x, -1.0, 1.0))
        return np.cos(k * theta)
    out = np.empty((n + 1, x.size), dtype=np.float64)
    out[0].fill(1.0)
    if n >= 1:
        out[1] = x
    if n >= 2:
        two_x = x + x
        prev2 = out[0]
        prev1 = out[1]
        for k in range(2, n + 1):
            cur = out[k]
            np.multiply(two_x, prev1, out=cur)
            cur -= prev2
            prev2 = prev1
            prev1 = cur
    return out


def _pow_basis_np(x: Any, n: int) -> Any:
    np = _require_numpy()
    out = np.empty((n + 1, x.size), dtype=np.float64)
    out[0].fill(1.0)
    for k in range(1, n + 1):
        np.multiply(out[k - 1], x, out=out[k])
    return out


def _interp_nan(x: float, xs: list[float], ys: list[float | None]) -> float:
    if not math.isfinite(x) or x < xs[0] - _VOL_EPS or x > xs[-1] + _VOL_EPS:
        return float("nan")
    x = min(max(x, xs[0]), xs[-1])
    i = bisect_left(xs, x)
    if i > 0 and abs(x - xs[i - 1]) <= 1e-12:
        value = ys[i - 1]
    elif i < len(xs) and abs(x - xs[i]) <= 1e-12:
        value = ys[i]
    elif i <= 0 or i >= len(xs):
        return float("nan")
    else:
        y0, y1 = ys[i - 1], ys[i]
        if y0 is None or y1 is None:
            return float("nan")
        f = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
        return float(y0) + f * (float(y1) - float(y0))
    if value is None:
        return float("nan")
    return float(value)


def _snap_index(vol: float, xs: list[float]) -> tuple[int | None, int | None]:
    if vol < xs[0] - _VOL_EPS or vol > xs[-1] + _VOL_EPS:
        return None, None
    vol = min(max(vol, xs[0]), xs[-1])
    i1 = max(1, min(len(xs) - 1, bisect_left(xs, vol)))
    i0 = i1 - 1
    if abs(vol - xs[i0]) <= _VOL_SNAP:
        return i0, None
    if abs(vol - xs[i1]) <= _VOL_SNAP:
        return i1, None
    return i0, i1


class BoundModel:
    """固定质量分数下的求值绑定：吸收浓度基函数并缓存物性权重。"""

    __slots__ = (
        "_mass",
        "_model",
        "_np_plan_cache",
        "_np_weights_cache",
        "_scalar_plan_cache",
        "_scalar_weights_cache",
        "_x_basis",
        "valid_hi_c",
        "valid_lo_c",
    )

    def __init__(self, model: Model, mass: float) -> None:
        self._model = model
        self._mass = mass
        self._np_weights_cache: dict[str, Any] = {}
        self._np_plan_cache: dict[tuple[str, ...], Any] = {}
        self._scalar_weights_cache: dict[str, tuple[float, ...]] = {}
        self._scalar_plan_cache: dict[tuple[str, ...], Any] = {}
        self.valid_lo_c, self.valid_hi_c = model.valid_range(mass)
        x_basis: dict[str, tuple[float, ...]] = {}
        for name, spec in model._specs.items():
            if spec.x_mode == _BASIS_CHEB:
                x_basis[name] = _cheb_basis_scalar(2.0 * mass - 1.0, len(spec.rows) - 1)
            else:
                x_basis[name] = _pow_basis_scalar(mass, len(spec.rows) - 1)
        self._x_basis = x_basis

    # -- 标量路径 -----------------------------------------------------------

    def _scalar_weights(self, name: str) -> tuple[float, ...]:
        """惰性吸收浓度维：返回固定浓度下的一维温度权重。"""
        cached = self._scalar_weights_cache.get(name)
        if cached is not None:
            return cached
        spec = self._model._specs[name]
        x_basis = self._x_basis[name]
        weights = tuple(math.sumprod(x_basis, column) for column in zip(*spec.rows, strict=False))
        self._scalar_weights_cache[name] = weights
        return weights

    def _scalar_plan(self, names: tuple[str, ...]) -> Any:
        plan = self._scalar_plan_cache.get(names)
        if plan is not None:
            return plan
        specs = self._model._specs
        cheb_deg = -1
        pow_deg = -1
        entries: list[tuple[str, _Spec, int]] = []
        for name in names:
            spec = specs[name]
            if spec.mode == _SPEC_CHEB:
                entry = (name, spec, _SPEC_CHEB)
                if spec.y_deg > cheb_deg:
                    cheb_deg = spec.y_deg
            elif spec.mode == _SPEC_POW:
                entry = (name, spec, _SPEC_POW)
                if spec.y_deg > pow_deg:
                    pow_deg = spec.y_deg
            else:
                entry = (name, spec, _SPEC_RECIP)
            entries.append(entry)
        plan = (tuple(entries), cheb_deg, pow_deg)
        self._scalar_plan_cache[names] = plan
        return plan

    def _scalar_y(self, spec: _Spec, t_c: float) -> tuple[float, ...]:
        if spec.mode == _SPEC_POW:
            return _pow_basis_scalar((t_c + 50.0) / 175.0, spec.y_deg)
        if spec.mode == _SPEC_RECIP:
            cold = 1.0 / (spec.t_min + 273.15)
            hot = 1.0 / (spec.t_max + 273.15)
            y = 2.0 * (1.0 / (t_c + 273.15) - hot) / (cold - hot) - 1.0
            return _cheb_basis_scalar(y, spec.y_deg)
        return _cheb_basis_scalar(2.0 * (t_c + 50.0) / 175.0 - 1.0, spec.y_deg)

    def eval_prop_scalar(self, name: str, t_c: float) -> float:
        spec = self._model._specs[name]
        y = self._scalar_y(spec, t_c)
        weights = self._scalar_weights_cache.get(name)
        if weights is None:
            weights = self._scalar_weights(name)
        total = math.sumprod(weights, y)
        return math.exp(total) if spec.exp else total

    def eval_props_scalar(self, names: tuple[str, ...], t_c: float) -> tuple[float, ...]:
        entries, cheb_deg, pow_deg = self._scalar_plan(names)
        y_cheb = _cheb_basis_scalar(2.0 * (t_c + 50.0) / 175.0 - 1.0, cheb_deg) if cheb_deg >= 0 else ()
        y_pow = _pow_basis_scalar((t_c + 50.0) / 175.0, pow_deg) if pow_deg >= 0 else ()
        weights_cache = self._scalar_weights_cache
        out: list[float] = []
        for name, spec, source in entries:
            if source == _SPEC_CHEB:
                y = y_cheb
            elif source == _SPEC_POW:
                y = y_pow
            else:
                y = self._scalar_y(spec, t_c)
            weights = weights_cache.get(name)
            if weights is None:
                weights = self._scalar_weights(name)
            if len(y) == len(weights):
                total = math.sumprod(weights, y)
            else:
                total = math.sumprod(weights, y[: len(weights)])
            out.append(math.exp(total) if spec.exp else total)
        return tuple(out)

    def eval_rows_scalar(self, t_c: float) -> tuple[float, ...]:
        return self.eval_props_scalar(PROPERTY_NAMES, t_c)

    # -- 数组路径 -----------------------------------------------------------

    def _np_weights(self, name: str) -> Any:
        np = _require_numpy()
        cached = self._np_weights_cache.get(name)
        if cached is None:
            spec = self._model._specs[name]
            tx = np.asarray(self._x_basis[name], dtype=np.float64)
            coef = np.asarray(spec.rows, dtype=np.float64)
            cached = tx @ coef
            self._np_weights_cache[name] = cached
        return cached

    def _np_plan(self, names: tuple[str, ...]) -> Any:
        """按基函数分组并预堆叠物性权重矩阵，减少批量求值固定开销。"""
        np = _require_numpy()
        specs = self._model._specs
        groups: dict[tuple[int, float, float], tuple[_Spec, list[tuple[_Spec, str, int]]]] = {}
        for row_index, name in enumerate(names):
            spec = specs[name]
            key = (spec.mode, spec.t_min, spec.t_max)
            group = groups.get(key)
            if group is None:
                group = (spec, [])
                groups[key] = group
            group[1].append((spec, name, row_index))
        plan: list[tuple[int, _Spec, int, tuple[int, ...], Any, tuple[bool, ...]]] = []
        for (mode, _t_min, _t_max), (spec0, entries) in groups.items():
            max_deg = max(spec.y_deg for spec, _name, _row in entries)
            weights = np.zeros((len(entries), max_deg + 1), dtype=np.float64)
            rows: list[int] = []
            exp_flags: list[bool] = []
            for local_index, (spec, name, row_index) in enumerate(entries):
                single = self._np_weights(name)
                weights[local_index, : single.size] = single
                rows.append(row_index)
                exp_flags.append(spec.exp)
            plan.append((mode, spec0, max_deg, tuple(rows), weights, tuple(exp_flags)))
        cached = tuple(plan)
        self._np_plan_cache[names] = cached
        return cached

    def eval_props_many(self, names: tuple[str, ...], t_arr: Any) -> Any:
        if not isinstance(names, tuple):
            names = tuple(names)
        np = _require_numpy()
        plan = self._np_plan_cache.get(names)
        if plan is None:
            plan = self._np_plan(names)
        out = np.empty((len(names), t_arr.size), dtype=np.float64)
        for mode, spec0, max_deg, rows, weights, exp_flags in plan:
            if mode == _SPEC_POW:
                basis = _pow_basis_np((t_arr + 50.0) / 175.0, max_deg)
            elif mode == _SPEC_RECIP:
                cold = 1.0 / (spec0.t_min + 273.15)
                hot = 1.0 / (spec0.t_max + 273.15)
                y = 2.0 * (1.0 / (t_arr + 273.15) - hot) / (cold - hot) - 1.0
                basis = _cheb_basis_np(y, max_deg)
            else:
                basis = _cheb_basis_np(2.0 * (t_arr + 50.0) / 175.0 - 1.0, max_deg)
            totals = weights @ basis[: max_deg + 1]
            if all(exp_flags):
                np.exp(totals, out=totals)
                for local_index, row_index in enumerate(rows):
                    out[row_index] = totals[local_index]
            elif not any(exp_flags):
                for local_index, row_index in enumerate(rows):
                    out[row_index] = totals[local_index]
            else:
                for local_index, row_index in enumerate(rows):
                    values = totals[local_index]
                    if exp_flags[local_index]:
                        values = np.exp(values)
                    out[row_index] = values
        return out

    def eval_prop_many(self, name: str, t_arr: Any) -> Any:
        return self.eval_props_many((name,), t_arr)[0]

    def eval_rows_many(self, t_arr: Any) -> Any:
        return self.eval_props_many(PROPERTY_NAMES, t_arr)


class Model:
    """单个数据集的内嵌系数模型（解码、契约与边界判定）。"""

    __slots__ = (
        "_coverage",
        "_has_coverage",
        "_phase_vol_basis",
        "_specs",
        "_surface_mass",
        "_surface_vol",
        "conversion",
        "dataset_id",
        "h_reference_c",
        "mass_bounds",
        "metadata",
        "pressure_kpa",
        "s_reference_c",
        "temperature_domain_c",
        "version",
    )

    def __init__(
        self, metadata: dict[str, Any], *, dataset_id: str, version: str, conversion: dict[str, float]
    ) -> None:
        self.dataset_id = dataset_id
        self.version = version
        self.conversion = conversion
        properties = metadata.get("properties")
        if not isinstance(properties, dict) or any(name not in properties for name in PROPERTY_NAMES):
            raise RuntimeDataError(f"{dataset_id} 内嵌模型缺少六物性系数")
        self._specs = {name: _Spec(name, properties[name]) for name in PROPERTY_NAMES}
        public_meta = dict(metadata)
        public_meta["properties"] = {
            name: {key: value for key, value in properties[name].items() if key != "coefficients"}
            for name in PROPERTY_NAMES
        }
        self.metadata = freeze(public_meta)
        validity = metadata.get("validity")
        domain = validity.get("domain") if isinstance(validity, dict) else None
        if not isinstance(domain, dict):
            raise RuntimeDataError(f"{dataset_id} 缺少 validity.domain")
        temp_domain = domain.get("temperature_c")
        if (
            not isinstance(temp_domain, (list, tuple))
            or len(temp_domain) != 2
            or not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in temp_domain)
        ):
            raise RuntimeDataError(f"{dataset_id} validity.domain.temperature_c 非法")
        self.temperature_domain_c = (float(temp_domain[0]), float(temp_domain[1]))
        mass_domain = domain.get("mass_fraction", [0.0, 1.0])
        if (
            not isinstance(mass_domain, (list, tuple))
            or len(mass_domain) != 2
            or not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in mass_domain)
        ):
            raise RuntimeDataError(f"{dataset_id} validity.domain.mass_fraction 非法")
        self.mass_bounds = (float(mass_domain[0]), float(mass_domain[1]))
        if not (0.0 <= self.mass_bounds[0] < self.mass_bounds[1] <= 1.0):
            raise RuntimeDataError(f"{dataset_id} 质量分数覆盖范围非法: {self.mass_bounds}")
        for ref_key in ("h_reference_c", "s_reference_c"):
            ref_value = metadata.get(ref_key)
            if isinstance(ref_value, bool) or not isinstance(ref_value, (int, float)):
                raise RuntimeDataError(f"{dataset_id} metadata.{ref_key} 非数值")
            setattr(self, ref_key, float(ref_value))
        surface = metadata.get("phase_surface")
        if not isinstance(surface, dict):
            raise RuntimeDataError(f"{dataset_id} 缺少 phase_surface")
        self._coverage = metadata.get("coverage")
        self._has_coverage = isinstance(self._coverage, dict)
        self._phase_vol_basis = self._has_coverage
        pressure = metadata.get("pressure_kpa", surface.get("pressure_kpa"))
        self.pressure_kpa = (
            float(pressure) if isinstance(pressure, (int, float)) and not isinstance(pressure, bool) else None
        )
        try:
            if self._phase_vol_basis:
                self._surface_vol = (
                    [float(x) for x in surface["vol_pct"]],
                    [None if x is None else float(x) for x in surface["freezing_c"]],
                    [None if x is None else float(x) for x in surface["boiling_c"]],
                )
            else:
                self._surface_mass = (
                    [float(x) for x in surface["mass_pct"]],
                    [None if x is None else float(x) for x in surface["freezing_c"]],
                    [None if x is None else float(x) for x in surface["boiling_c"]],
                )
            if self._has_coverage:
                cov = self._coverage
                cov_vol = [float(x) for x in cov["vol_pct"]]
                cov_props: dict[str, tuple[list[float], list[float | None], list[float | None]]] = {}
                for name in PROPERTY_NAMES:
                    item = cov["properties"][name]
                    cov_props[name] = (
                        cov_vol,
                        [None if x is None else float(x) for x in item["lower_c"]],
                        [None if x is None else float(x) for x in item["upper_c"]],
                    )
                self._coverage = cov_props
        except (KeyError, TypeError, ValueError) as exc:
            raise RuntimeDataError(f"{dataset_id} phase_surface/coverage 结构非法: {exc}") from exc

    # -- 浓度换算 -----------------------------------------------------------

    def mass_to_volume(self, mass: float) -> float:
        rho_w = self.conversion["rho_w20_c"]
        rho_eg = self.conversion["rho_eg20_c"]
        return mass * rho_w / (rho_eg * (1.0 - mass) + mass * rho_w)

    def volume_to_mass(self, volume: float) -> float:
        rho_w = self.conversion["rho_w20_c"]
        rho_eg = self.conversion["rho_eg20_c"]
        return volume * rho_eg / (volume * rho_eg + (1.0 - volume) * rho_w)

    # -- 相界与有效域 -------------------------------------------------------

    def phase_limits(self, mass: float) -> tuple[float, float]:
        """物理冰点/沸点（°C）：仅由相界曲面决定。"""
        if self._phase_vol_basis:
            xs, fr, bo = self._surface_vol
            vol = self.mass_to_volume(mass) * 100.0
            return _interp_nan(vol, xs, fr), _interp_nan(vol, xs, bo)
        xs, fr, bo = self._surface_mass
        mass_pct = mass * 100.0
        return _interp_nan(mass_pct, xs, fr), _interp_nan(mass_pct, xs, bo)

    def _coverage_limits(self, name: str, mass: float) -> tuple[float, float]:
        xs, lower, upper = self._coverage[name]
        vol = self.mass_to_volume(mass) * 100.0
        i0, i1 = _snap_index(vol, xs)
        if i0 is None:
            return float("nan"), float("nan")
        if i1 is None:
            lo, hi = lower[i0], upper[i0]
            return (float("nan") if lo is None else float(lo)), (float("nan") if hi is None else float(hi))
        vals = (lower[i0], lower[i1], upper[i0], upper[i1])
        if any(x is None for x in vals):
            return float("nan"), float("nan")
        lows = (float(lower[i0]), float(lower[i1]))  # type: ignore[arg-type]
        highs = (float(upper[i0]), float(upper[i1]))  # type: ignore[arg-type]
        return max(lows), min(highs)

    def valid_range(self, mass: float) -> tuple[float, float]:
        """六物性均可用且处于单相区的温度区间（°C）。"""
        nan = float("nan")
        if not math.isfinite(mass) or not (0.0 <= mass <= 1.0):
            return nan, nan
        m_lo, m_hi = self.mass_bounds
        if mass < m_lo or mass > m_hi:
            return nan, nan
        freezing, boiling = self.phase_limits(mass)
        if not (math.isfinite(freezing) and math.isfinite(boiling)):
            return nan, nan
        lo = max(self.temperature_domain_c[0], freezing)
        hi = min(self.temperature_domain_c[1], boiling)
        if self._has_coverage:
            for name in PROPERTY_NAMES:
                c_lo, c_hi = self._coverage_limits(name, mass)
                if not (math.isfinite(c_lo) and math.isfinite(c_hi)):
                    return nan, nan
                lo = max(lo, c_lo)
                hi = min(hi, c_hi)
        if lo > hi:
            return nan, nan
        return float(lo), float(hi)

    def bind(self, mass: float) -> BoundModel:
        return BoundModel(self, mass)


__all__ = ["BoundModel", "Model", "decode_module", "freeze"]
