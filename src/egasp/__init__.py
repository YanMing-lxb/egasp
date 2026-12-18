"""egasp 库级入口 — 轻量，仅导入 numpy/data/core/compiled。

CLI 入口通过 ``python -m egasp`` 触发（即 ``__main__.py``），不在本文件 eager 导入。
"""

from functools import lru_cache
from typing import Any

from egasp.compiled import (
    CompiledMixture,
    compile_mixture,
    compile_tp5_mixture,
    normalize_dataset,
)
from egasp.core import EGASP
from egasp.data.egw_tp5 import TP5Runtime
from egasp.exceptions import (
    EGASPError,
    InvalidInputError,
    PropertyOutOfRangeError,
    RuntimeDataError,
)
from egasp.version import __version__


@lru_cache(maxsize=2)
def _get_eg(dataset: str = "tp5") -> EGASP:
    return EGASP(normalize_dataset(dataset))


def prop(*args: Any, dataset: str = "tp5", **kwargs: Any) -> Any:
    return _get_eg(dataset).prop(*args, **kwargs)


def props(*args: Any, dataset: str = "tp5", **kwargs: Any) -> Any:
    return _get_eg(dataset).props(*args, **kwargs)


def fb_props(*args: Any, dataset: str = "tp5", **kwargs: Any) -> Any:
    return _get_eg(dataset).fb_props(*args, **kwargs)


def main() -> int:
    """CLI 入口 — lazy import __main__，避免核心 import 路径携带 rich/argparse。"""
    from egasp.__main__ import main as _cli_main

    return _cli_main()


__all__ = [
    "CompiledMixture",
    "EGASP",
    "EGASPError",
    "InvalidInputError",
    "PropertyOutOfRangeError",
    "RuntimeDataError",
    "TP5Runtime",
    "__version__",
    "compile_mixture",
    "compile_tp5_mixture",
    "fb_props",
    "main",
    "prop",
    "props",
]
