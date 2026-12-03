"""egasp 库级入口 — 轻量，仅导入 numpy/data/core/compiled。

CLI 入口通过 ``python -m egasp`` 触发（即 ``__main__.py``），不在本文件 eager 导入。
这样 ``import egasp`` 的启动时间从 ~1.6s 降到 <10ms。
"""

from typing import Any

from egasp.compiled import CompiledEGMixture, PropertyWorkspace, compile_mixture
from egasp.core import EGASP
from egasp.exceptions import (
    CompilationError,
    EGASPError,
    InvalidInputError,
    MissingPropertyDataError,
    PropertyOutOfRangeError,
)
from egasp.version import __version__

# 模块级兼容单例 — 惰性构造，避免 import 阶段实例化 EGASP
_eg: EGASP | None = None


def _get_eg() -> EGASP:
    global _eg
    if _eg is None:
        _eg = EGASP()
    return _eg


def prop(*args: Any, **kwargs: Any) -> Any:
    return _get_eg().prop(*args, **kwargs)


def props(*args: Any, **kwargs: Any) -> Any:
    return _get_eg().props(*args, **kwargs)


def fb_props(*args: Any, **kwargs: Any) -> Any:
    return _get_eg().fb_props(*args, **kwargs)


concentration_type_to_chinese = EGASP.concentration_type_to_chinese


def main() -> int:
    """CLI 入口 — lazy import __main__，避免核心 import 路径携带 rich/argparse。"""
    from egasp.__main__ import main as _cli_main

    return _cli_main()


__all__ = [
    "EGASP",
    "CompilationError",
    "CompiledEGMixture",
    "EGASPError",
    "InvalidInputError",
    "MissingPropertyDataError",
    "PropertyOutOfRangeError",
    "PropertyWorkspace",
    "__version__",
    "compile_mixture",
    "concentration_type_to_chinese",
    "fb_props",
    "main",
    "prop",
    "props",
]
