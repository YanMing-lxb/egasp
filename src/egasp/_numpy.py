"""运行时唯一的 numpy 懒加载入口。"""

from __future__ import annotations

from typing import Any

_NUMPY_HINT = "egasp 的数组/批量接口需要 numpy：请安装 egasp[array] 或 numpy"
_NP: Any = None


def require_numpy() -> Any:
    """按需导入并缓存 numpy；确保 ``import egasp`` 不会提前加载 numpy。"""
    global _NP
    if _NP is None:
        try:
            import numpy as np
        except Exception as exc:  # pragma: no cover - 取决于运行环境
            raise ImportError(_NUMPY_HINT) from exc
        _NP = np
    return _NP


__all__ = ["require_numpy"]
