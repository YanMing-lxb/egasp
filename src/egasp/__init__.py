"""egasp 乙二醇水溶液物性库 — 轻量公共入口。

公开 API 收敛为 ``Mixture`` / ``State`` / ``Property`` / ``PhaseStatus`` 与
固定布局常量；不急切导入 numpy、rich 或内嵌系数模型。命令行入口通过
``python -m egasp`` 或 ``egasp`` 命令触发。
"""

from __future__ import annotations

from egasp._properties import (
    PROPERTY_INDEX,
    PROPERTY_NAMES,
    PROPERTY_UNITS,
    PhaseStatus,
    Property,
)
from egasp._state import State
from egasp.exceptions import (
    EGASPError,
    InvalidInputError,
    PropertyOutOfRangeError,
    RuntimeDataError,
)
from egasp.mixture import Mixture
from egasp.version import __version__


def main() -> int:
    """CLI 入口 — lazy import __main__，避免核心 import 路径加载 rich/argparse。"""
    from egasp.__main__ import main as _cli_main

    return _cli_main()


__all__ = [
    "EGASPError",
    "InvalidInputError",
    "Mixture",
    "PROPERTY_INDEX",
    "PROPERTY_NAMES",
    "PROPERTY_UNITS",
    "PhaseStatus",
    "Property",
    "PropertyOutOfRangeError",
    "RuntimeDataError",
    "State",
    "__version__",
    "main",
]
