"""egasp 库级入口 — 轻量；不 eager 导入 numpy / rich。

CLI 入口通过 ``python -m egasp`` 触发（即 ``__main__.py``），不在本文件 eager 导入。
"""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING, Any

from egasp.compiled import (
    CompiledMixture,
    compile_mixture,
    compile_sr1_mixture,
    compile_tp5_mixture,
    normalize_dataset,
)
from egasp.core import EGASP
from egasp.exceptions import (
    EGASPError,
    InvalidInputError,
    PropertyOutOfRangeError,
    RuntimeDataError,
)
from egasp.results import FBPropsResult, PropsResult, State
from egasp.version import __version__

if TYPE_CHECKING:
    import numpy as np

    from egasp.data.egw_sr1 import SR1Runtime
    from egasp.data.egw_tp5 import TP5Runtime


@lru_cache(maxsize=2)
def _get_eg(dataset: str = "tp5") -> EGASP:
    return EGASP(normalize_dataset(dataset))


def prop(
    temp: float | np.ndarray,
    conc: float,
    egp_key: str,
    temp_unit: str = "C",
    *,
    query_type: str = "volume",
    dataset: str = "tp5",
) -> float | np.ndarray:
    """按物性名查询；等价于 ``EGASP(dataset).prop(temp, conc, egp_key, temp_unit, query_type=query_type)``。"""
    return _get_eg(dataset).prop(temp, conc, egp_key, temp_unit, query_type=query_type)


def props(
    query_temp: float,
    query_type: str = "volume",
    query_value: float = 0.5,
    temp_unit: str = "C",
    *,
    dataset: str = "tp5",
) -> PropsResult:
    """一次性返回 ``PropsResult(mass, volume, freezing, boiling, rho, cp, k, mu, h, s)``。"""
    return _get_eg(dataset).props(query_temp, query_type, query_value, temp_unit)


def fb_props(
    query: float,
    query_type: str = "volume",
    *,
    temp_unit: str = "C",
    dataset: str = "tp5",
) -> FBPropsResult:
    """按浓度查询 ``FBPropsResult(mass, volume, freezing, boiling)``；``temp_unit`` 决定冰沸点单位。"""
    return _get_eg(dataset).fb_props(query, query_type, temp_unit=temp_unit)


def state(
    query_temp: float,
    query_type: str = "volume",
    query_value: float = 0.5,
    temp_unit: str = "C",
    *,
    dataset: str = "tp5",
) -> State:
    """返回命名结果对象 ``State``。"""
    return _get_eg(dataset).state(query_temp, query_type, query_value, temp_unit)


def phase(
    query_temp: float,
    query_type: str = "volume",
    query_value: float = 0.5,
    temp_unit: str = "C",
    *,
    dataset: str = "tp5",
) -> str:
    """返回 ``single_phase`` / ``phase_invalid``。"""
    return _get_eg(dataset).phase(query_temp, query_type, query_value, temp_unit)


def derived(
    query_temp: float,
    query_type: str = "volume",
    query_value: float = 0.5,
    temp_unit: str = "C",
    *,
    dataset: str = "tp5",
) -> dict[str, float]:
    """按定义返回派生量 ``nu`` / ``alpha`` / ``pr``。"""
    return _get_eg(dataset).derived(query_temp, query_type, query_value, temp_unit)


def main() -> int:
    """CLI 入口 — lazy import __main__，避免核心 import 路径携带 rich/argparse。"""
    from egasp.__main__ import main as _cli_main

    return _cli_main()


def __getattr__(name: str) -> Any:
    """延迟导出 ``TP5Runtime`` / ``SR1Runtime``，保持 ``import egasp`` 不加载内嵌模型模块。"""
    if name == "TP5Runtime":
        from egasp.data.egw_tp5 import TP5Runtime

        return TP5Runtime
    if name == "SR1Runtime":
        from egasp.data.egw_sr1 import SR1Runtime

        return SR1Runtime
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "CompiledMixture",
    "EGASP",
    "EGASPError",
    "FBPropsResult",
    "InvalidInputError",
    "PropsResult",
    "PropertyOutOfRangeError",
    "RuntimeDataError",
    "SR1Runtime",
    "State",
    "TP5Runtime",
    "__version__",
    "compile_mixture",
    "compile_sr1_mixture",
    "compile_tp5_mixture",
    "derived",
    "fb_props",
    "main",
    "phase",
    "prop",
    "props",
    "state",
]
