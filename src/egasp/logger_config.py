"""CLI 日志配置，按 verbose 切换 DEBUG / WARNING 级别。"""

from __future__ import annotations

import logging

from rich.console import Console
from rich.logging import RichHandler

_FORMAT = "%(message)s"


def setup_logger(verbose: bool) -> None:
    """将日志写入标准错误，标准输出用于查询结果。"""
    logging.basicConfig(
        force=True,
        level=logging.DEBUG if verbose else logging.WARNING,
        format=_FORMAT,
        datefmt="[%X]",
        handlers=[
            RichHandler(
                console=Console(stderr=True),
                show_level=True,
                show_time=False,
                markup=True,
                show_path=False,
            )
        ],
    )
