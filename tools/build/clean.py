"""清理本地构建目录与开发缓存。"""

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import ROOT_DIR  # noqa: E402


def _remove(path: Path) -> bool:
    """删除文件或目录；不存在视为已清理，失败返回 False。"""
    if not path.exists():
        return True
    try:
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
    except OSError as exc:
        print(f"✗ 删除失败：{path}: {exc}")
        return False
    print(f"✓ 已删除：{path}")
    return True


def main() -> int:
    # dist/ 与根 build/ 是构建产物；records/ 与 assets/ 是 just download 的发布暂存
    # （含候选清单与候选运行记录），清理后需重新 just download；其余缓存可随时再生。
    targets = [
        ROOT_DIR / "dist",
        ROOT_DIR / "build",
        ROOT_DIR / "records",
        ROOT_DIR / "assets",
        ROOT_DIR / ".pytest_cache",
        ROOT_DIR / ".ruff_cache",
        ROOT_DIR / ".coverage",
        ROOT_DIR / "htmlcov",
    ]
    targets.extend(sorted((ROOT_DIR / "src").glob("*.egg-info")))
    for tree in (ROOT_DIR / "src", ROOT_DIR / "tests", ROOT_DIR / "tools"):
        if tree.exists():
            targets.extend(sorted(tree.rglob("__pycache__")))

    results = [_remove(path) for path in targets]
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
