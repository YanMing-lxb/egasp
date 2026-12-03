"""清理本地构建目录。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import ROOT_DIR  # noqa: E402
from shared.utils import delete_folder  # noqa: E402


def main() -> int:
    # 当前构建产物统一落在 dist/；根目录 build/ 是退役 PyInstaller 链路的残留，不再清理。
    results = [delete_folder(ROOT_DIR / "dist")]
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
