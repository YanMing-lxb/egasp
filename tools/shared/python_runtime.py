"""从仓库根的 .python-version 派生私有运行时文件名，避免多处硬编码版本。"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PYTHON_VERSION = (ROOT / ".python-version").read_text(encoding="utf-8").strip()
_PYTHON_VERSION_PARTS = tuple(int(part) for part in PYTHON_VERSION.split("."))
if len(_PYTHON_VERSION_PARTS) < 2:
    raise ValueError(f".python-version 格式无效：{PYTHON_VERSION!r}")
PYTHON_XY = f"{_PYTHON_VERSION_PARTS[0]}.{_PYTHON_VERSION_PARTS[1]}"
PYTHON_TAG = f"python{_PYTHON_VERSION_PARTS[0]}{_PYTHON_VERSION_PARTS[1]}"
PYTHON_DLL = f"{PYTHON_TAG}.dll"
PYTHON_ZIP = f"{PYTHON_TAG}.zip"
PYTHON_LIB = f"{PYTHON_TAG}.lib"
PYTHON_PTH = f"{PYTHON_TAG}._pth"
