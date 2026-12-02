"""日志配置 — RichHandler 输出，按 verbose 切换 INFO / WARNING 级别。"""

from __future__ import annotations

import logging

from rich.logging import RichHandler

_FORMAT = "%(message)s"


def setup_logger(verbose: bool) -> logging.Logger:
    """配置并返回名为 ``egasp`` 的日志记录器。

    Parameters
    ----------
    verbose:
        ``True`` 输出 INFO 及以上详细日志；``False`` 仅输出 WARNING 及以上。
    """
    level = "INFO" if verbose else "WARNING"
    logging.basicConfig(
        force=True,
        level=level,
        format=_FORMAT,
        datefmt="[%X]",
        handlers=[
            RichHandler(
                show_level=True,
                show_time=False,
                markup=True,
                show_path=False,
            )
        ],
    )
    return logging.getLogger("egasp")
