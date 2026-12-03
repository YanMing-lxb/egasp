"""创建并推送版本标签（本地打 tag 入口；PyPI/GitHub Release 由远端工作流完成）。

标签守卫：已存在同名标签时先比对其指向的 SHA 与当前 HEAD —— 一致视为上次中断
后的可重试场景，跳过创建；不一致则拒绝覆盖，避免误删旧版本标签。

用法：
    uv run python tools/release/upload.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import __version__  # noqa: E402
from shared.utils import console, run_command  # noqa: E402


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def upload() -> None:
    tag_name = f"v{__version__}"

    existing = _git("tag", "-l", tag_name)
    if existing.returncode != 0:
        console.print(f"✗ 检查标签 {tag_name} 失败: {existing.stderr.strip()}", style="error")
        sys.exit(1)

    if existing.stdout.strip():
        head = _git("rev-parse", "HEAD")
        tag_sha = _git("rev-list", "-n", "1", tag_name)
        if (
            head.returncode != 0
            or tag_sha.returncode != 0
            or head.stdout.strip() != tag_sha.stdout.strip()
        ):
            console.print(
                f"✗ 标签 {tag_name} 已存在且不指向当前 HEAD，拒绝覆盖；"
                f"请先确认版本号或手动处理旧标签",
                style="error",
            )
            sys.exit(1)
        console.print(f"ℹ️ 标签 {tag_name} 已存在并指向当前 HEAD，跳过创建", style="info")
    else:
        created = run_command(
            command=["git", "tag", tag_name],
            success_msg=f"标签 {tag_name} 创建成功",
            error_msg=f"标签 {tag_name} 创建失败",
            process_name="创建标签",
        )
        if not created:
            console.print("✗ 标签创建失败，已停止发布", style="error")
            sys.exit(1)

    pushed = run_command(
        command=["git", "push", "origin", tag_name],
        success_msg=f"标签 {tag_name} 推送成功",
        error_msg=f"标签 {tag_name} 推送失败",
        process_name="推送标签",
    )
    if not pushed:
        console.print("✗ 标签推送失败，已停止发布", style="error")
        sys.exit(1)

    console.log(f"已推送标签 {tag_name}。Release 工作流将生成候选草稿，公开发布需验收后手动晋升。")


def main() -> None:
    upload()


if __name__ == "__main__":
    main()
