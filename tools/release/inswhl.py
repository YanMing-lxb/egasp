"""安装当前源码版本的本地 wheel，用于测试打包后的程序。"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import PROJECT_NAME, ROOT_DIR, __version__  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="只验证并显示将安装的 wheel")
    args = parser.parse_args()

    dist = ROOT_DIR / "dist"
    wheels = sorted(path for path in dist.glob(f"{PROJECT_NAME}-{__version__}-*.whl") if path.is_file())
    if not wheels:
        print(f"未找到 {PROJECT_NAME} {__version__} 的 wheel，请先运行 make whl。", file=sys.stderr)
        return 1
    if len(wheels) > 1:
        print(f"当前版本存在多个 wheel：{', '.join(path.name for path in wheels)}", file=sys.stderr)
        return 1

    wheel = wheels[0]
    if args.check:
        print(wheel)
        return 0

    return subprocess.run(
        ["uv", "tool", "install", "--reinstall-package", PROJECT_NAME, str(wheel)],
        check=False,
    ).returncode


if __name__ == "__main__":
    sys.exit(main())
