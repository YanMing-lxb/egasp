"""安装本地构建的 wheel 包，用于测试安装后的程序行为。

注意：不要在 ``uv run`` 里再调 ``uv tool``：父 uv 会持有工具目录锁，
Windows 上子 uv 可能因 `.lock` 拒绝访问。Makefile 的 ``inswhl`` 目标
在外层 uv 直接执行；本脚本仅作为命令行备用入口。

用法：
    uv run python tools/release/inswhl.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import PROJECT_NAME, ROOT_DIR  # noqa: E402
from shared.utils import console, run_command  # noqa: E402


def inswhl() -> bool:
    console.print("📦 开始安装测试 EGASP", style="status")

    uninstall_success = run_command(
        command=["uv", "pip", "uninstall", PROJECT_NAME],
        success_msg="旧版 EGASP 卸载完成",
        error_msg="旧版 EGASP 卸载失败",
        process_name="卸载旧版 EGASP",
    )

    whl_files = list((ROOT_DIR / "dist").glob("*.whl"))
    if not whl_files:
        raise FileNotFoundError("dist 目录中没有找到 .whl 文件")

    install_success = run_command(
        command=["uv", "pip", "install", str(whl_files[0])],
        success_msg="测试 EGASP 安装完成",
        error_msg="测试 EGASP 安装失败",
        process_name="安装测试版 EGASP",
    )
    return uninstall_success and install_success


def main() -> None:
    if not inswhl():
        sys.exit(1)


if __name__ == "__main__":
    main()
