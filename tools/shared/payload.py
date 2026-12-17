"""表格私有运行时载荷的文件忽略规则（bridge 构建与 candidate 校验共用）。"""

from __future__ import annotations

import fnmatch
from pathlib import Path

# 历史数据包仅保留在源码树供回归/溯源，运行期只使用内嵌系数模块，不进入载荷。
IGNORED_PART_NAMES = frozenset({"__pycache__", "egw-tp5", "egw-sr1"})
IGNORED_FILE_PATTERNS = ("egasp-icon.svg", "egasp-icon.png", "egasp.ico", "*.po", "*.pot")
PACKAGE_IGNORE_PATTERNS = (
    "__pycache__",
    *IGNORED_FILE_PATTERNS,
    "egw-tp5",
    "egw-sr1",
)


def is_ignored_package_path(relative: Path) -> bool:
    """判断包内相对路径是否属于载荷排除项（目录段或文件名匹配）。"""
    if any(part in IGNORED_PART_NAMES for part in relative.parts[:-1]):
        return True
    return any(fnmatch.fnmatch(relative.name, pattern) for pattern in IGNORED_FILE_PATTERNS)
