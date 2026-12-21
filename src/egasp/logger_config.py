"""CLI 日志配置，按 verbose 切换 DEBUG / WARNING 级别。"""

from __future__ import annotations

import logging
import sys

# 与 CLI 展示层保持同一版心（74 列）与级别列宽（9 列）。
_LAYOUT_WIDTH = 74
_LEVEL_PREFIX_WIDTH = 9


def _aligned_handler_class() -> type[logging.Handler]:
    """延迟构造对齐版 RichHandler，避免非 verbose 路径导入 rich。"""
    from rich.console import Console
    from rich.logging import RichHandler
    from rich.text import Text

    class _AlignedRichHandler(RichHandler):
        """把日志按 74 列版心折行，续行与正文首列（9 列）对齐。"""

        def __init__(self) -> None:
            console = Console(stderr=True, width=_LAYOUT_WIDTH, highlight=False)
            super().__init__(
                console=console,
                show_level=True,
                show_time=False,
                markup=False,
                show_path=False,
            )

        def emit(self, record: logging.LogRecord) -> None:
            try:
                message = self.format(record)
                if record.exc_info:
                    if not record.exc_text:
                        record.exc_text = self.formatException(record.exc_info)
                    message = f"{message}\n{record.exc_text}"
                renderable = self.render_message(record, message)
                body = renderable if isinstance(renderable, Text) else Text(str(renderable))
                prefix = self.get_level_text(record)
                padding = max(1, _LEVEL_PREFIX_WIDTH - len(prefix.plain))
                prefix.append(" " * padding)

                lines = body.wrap(self.console, max(1, _LAYOUT_WIDTH - _LEVEL_PREFIX_WIDTH))
                for index, line in enumerate(lines):
                    output = Text()
                    if index == 0:
                        output.append_text(prefix)
                    else:
                        output.append(" " * _LEVEL_PREFIX_WIDTH)
                    line.rstrip()
                    output.append_text(line)
                    self.console.print(output, no_wrap=True, overflow="crop")
            except Exception:
                self.handleError(record)

    return _AlignedRichHandler


def setup_logger(verbose: bool) -> None:
    """配置 egasp 命名空间日志写到标准错误，不触碰宿主应用的 root logger。

    verbose=True 才导入 rich 并对齐 74 列版式；
    verbose=False 使用标准库 StreamHandler，避免 CLI 非调试路径加载 rich。
    """
    logger = logging.getLogger("egasp")
    logger.handlers.clear()
    logger.setLevel(logging.DEBUG if verbose else logging.WARNING)
    logger.propagate = False
    if verbose:
        logger.addHandler(_aligned_handler_class()())
    else:
        logger.addHandler(logging.StreamHandler(sys.stderr))
