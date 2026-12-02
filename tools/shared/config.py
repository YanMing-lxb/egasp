"""项目级路径与版本常量 — tools 脚本的单一事实来源。

不通过 ``src`` 包导入版本号，避免工具脚本依赖运行时安装；版本号直接从
``src/egasp/version.py`` 正则解析，与 PyTeXMK 工具链保持一致。
"""

from __future__ import annotations

import re
from pathlib import Path

PROJECT_NAME = "egasp"
ROOT_DIR = Path(__file__).resolve().parent.parent.parent
TOOLS_DIR = ROOT_DIR / "tools"
SRC_DIR = ROOT_DIR / "src" / PROJECT_NAME
ENTRY_POINT = SRC_DIR / "__main__.py"
DATA_DIR = SRC_DIR / "data"
SRC_LOCALE_DIR = SRC_DIR / "locale"
POT_DIR = SRC_LOCALE_DIR / "templates"
ICO_PATH = DATA_DIR / "egasp.ico"
ICON_FILE = ICO_PATH
# 图标重生成的母版：当前与打包用 ico 同文件；将来换成高清 PNG/矢量母版时只改这里。
LOGO_SOURCE = ICO_PATH
EXCEL_ADDIN_DIR = ROOT_DIR / "excel_addin"
BABEL_CFG_PATH = ROOT_DIR / "babel.cfg"
BAT_PATH = TOOLS_DIR / "build" / "configure_egasp_env.bat"


def _read_version() -> str:
    version_file = SRC_DIR / "version.py"
    match = re.search(
        r'__version__\s*=\s*["\']([^"\']+)["\']',
        version_file.read_text(encoding="utf-8"),
    )
    if match:
        return match.group(1)
    raise RuntimeError(f"无法从 {version_file} 解析 __version__")


__version__ = _read_version()

__all__ = [
    "BABEL_CFG_PATH",
    "BAT_PATH",
    "DATA_DIR",
    "ENTRY_POINT",
    "EXCEL_ADDIN_DIR",
    "ICON_FILE",
    "ICO_PATH",
    "LOGO_SOURCE",
    "POT_DIR",
    "PROJECT_NAME",
    "ROOT_DIR",
    "SRC_DIR",
    "SRC_LOCALE_DIR",
    "TOOLS_DIR",
    "__version__",
]
