"""CLI 日志配置，按 verbose 切换 DEBUG / WARNING 级别。"""

from __future__ import annotations

import logging

from rich.console import Console
from rich.logging import RichHandler


def setup_logger(verbose: bool) -> None:
    """配置 egasp 命名空间日志写到标准错误，不触碰宿主应用的 root logger。"""
    logger = logging.getLogger("egasp")
    logger.handlers.clear()
    logger.setLevel(logging.DEBUG if verbose else logging.WARNING)
    logger.propagate = False
    logger.addHandler(
        RichHandler(
            console=Console(stderr=True),
            show_level=True,
            show_time=False,
            markup=False,
            show_path=False,
        )
    )
