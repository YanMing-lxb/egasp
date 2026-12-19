"""CLI 日志配置，按 verbose 切换 DEBUG / WARNING 级别。"""

from __future__ import annotations

import logging
import sys


def setup_logger(verbose: bool) -> None:
    """配置 egasp 命名空间日志写到标准错误，不触碰宿主应用的 root logger。

    verbose=True 才导入 rich 的 RichHandler（带级别标签与颜色）；
    verbose=False 使用标准库 StreamHandler，避免 CLI 非调试路径加载 rich。
    """
    logger = logging.getLogger("egasp")
    logger.handlers.clear()
    logger.setLevel(logging.DEBUG if verbose else logging.WARNING)
    logger.propagate = False
    if verbose:
        from rich.console import Console
        from rich.logging import RichHandler

        logger.addHandler(
            RichHandler(
                console=Console(stderr=True),
                show_level=True,
                show_time=False,
                markup=False,
                show_path=False,
            )
        )
    else:
        logger.addHandler(logging.StreamHandler(sys.stderr))
