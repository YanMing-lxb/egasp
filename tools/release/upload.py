"""创建并推送版本标签（本地打 tag 入口；PyPI/GitHub Release 由远端工作流完成）。

标签守卫：已存在同名标签时先比对其指向的 SHA 与当前 HEAD —— 一致视为上次中断
后的可重试场景，跳过创建；不一致则拒绝覆盖，避免误删旧版本标签。

用法：
    uv run python tools/release/upload.py
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import ROOT_DIR, __version__  # noqa: E402
from shared.utils import console, run_command  # noqa: E402

from release.changelog_notes import extract  # noqa: E402
from release.github_release import DEFAULT_WAIT_INTERVAL, repo_slug, resolve_candidate_run  # noqa: E402


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _abort(message: str) -> NoReturn:
    console.print(f"✗ {message}", style="error")
    console.print(
        "下一步：按上方提示修正后重新运行 just upload；若远端已存在指向旧提交的标签，先确认是否需要调整版本号或手动处理旧标签。",
        style="warning",
    )
    sys.exit(1)


def _extract_release_notes(tag_name: str) -> str:
    changelog = ROOT_DIR / "CHANGELOG.md"
    if "## 未发布" in changelog.read_text(encoding="utf-8"):
        _abort("CHANGELOG.md 仍存在“未发布”章节，请先合并到当前版本")
    try:
        body = extract(tag_name, changelog)
    except ValueError as exc:
        _abort(f"无法从 CHANGELOG.md 提取 {tag_name} 发布说明: {exc}")
    if not body.strip():
        _abort(f"{tag_name} 发布说明为空")
    return body


def _preflight(tag_name: str) -> None:
    status = _git("status", "--porcelain")
    if status.returncode != 0:
        _abort(f"检查工作区失败: {status.stderr.strip()}")
    if status.stdout.strip():
        _abort("工作区存在未提交改动，请先提交并推送后再打标签")

    branch = _git("branch", "--show-current")
    if branch.returncode != 0 or branch.stdout.strip() != "main":
        _abort(f"发布标签只能从 main 分支创建，当前为 {branch.stdout.strip() or '未知'}")

    head = _git("rev-parse", "HEAD")
    if head.returncode != 0:
        _abort(f"读取 HEAD 失败: {head.stderr.strip()}")
    head_sha = head.stdout.strip()

    remote = _git("ls-remote", "origin", "refs/heads/main", f"refs/tags/{tag_name}", f"refs/tags/{tag_name}^{{}}")
    if remote.returncode != 0:
        _abort(f"读取远端分支/标签失败: {remote.stderr.strip()}")
    remote_main = None
    remote_tag_shas: set[str] = set()
    for line in remote.stdout.splitlines():
        parts = line.split()
        if len(parts) != 2:
            continue
        sha, ref = parts
        if ref == "refs/heads/main":
            remote_main = sha
        elif ref in (f"refs/tags/{tag_name}", f"refs/tags/{tag_name}^{{}}"):
            remote_tag_shas.add(sha)
    if remote_main != head_sha:
        _abort("本地 HEAD 与 origin/main 不一致，请先推送或同步 main 分支")
    if remote_tag_shas and head_sha not in remote_tag_shas:
        _abort(f"远端标签 {tag_name} 已存在且不指向当前 HEAD，拒绝覆盖")

    _extract_release_notes(tag_name)


def _head_sha() -> str:
    result = _git("rev-parse", "HEAD")
    if result.returncode != 0 or not result.stdout.strip():
        _abort(f"读取 HEAD 失败: {result.stderr.strip()}")
    return result.stdout.strip()


def upload(*, wait: bool = True, interval: int = DEFAULT_WAIT_INTERVAL) -> int:
    tag_name = f"v{__version__}"

    _preflight(tag_name)

    existing = _git("tag", "-l", tag_name)
    if existing.returncode != 0:
        console.print(f"✗ 检查标签 {tag_name} 失败: {existing.stderr.strip()}", style="error")
        sys.exit(1)

    if existing.stdout.strip():
        head = _git("rev-parse", "HEAD")
        tag_sha = _git("rev-list", "-n", "1", tag_name)
        if head.returncode != 0 or tag_sha.returncode != 0 or head.stdout.strip() != tag_sha.stdout.strip():
            console.print(
                f"✗ 标签 {tag_name} 已存在且不指向当前 HEAD，拒绝覆盖；请先确认版本号或手动处理旧标签",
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
            console.print("下一步：根据上方错误修正后重新运行 just upload。", style="warning")
            sys.exit(1)

    pushed = run_command(
        command=["git", "push", "origin", tag_name],
        success_msg=f"标签 {tag_name} 推送成功",
        error_msg=f"标签 {tag_name} 推送失败",
        process_name="推送标签",
    )
    if not pushed:
        console.print("✗ 标签推送失败，已停止发布", style="error")
        console.print(
            "下一步：检查网络与远端权限后重新运行 just upload（标签已在本地时不会重复创建）。", style="warning"
        )
        sys.exit(1)

    console.print(f"ℹ️ 已推送标签 {tag_name}。Release 工作流将生成候选草稿，公开发布需验收后手动晋升。", style="info")
    if not wait:
        console.print(
            "下一步：运行 just download 下载候选工件并生成验收模板（会自动等待标签构建完成直到出结果）。", style="info"
        )
        return 0

    head_sha = _head_sha()
    try:
        slug = repo_slug()
        run = resolve_candidate_run(slug, tag_name, head_sha, wait=True, interval=interval, log=console.print)
        console.print(
            f"✓ 标签 {tag_name} 的 Release 构建已成功（运行 #{run['id']}：{run.get('html_url', '')}）", style="success"
        )
    except (ValueError, OSError) as exc:
        console.print(f"✗ 标签 {tag_name} 已推送，但等待构建结果失败：{exc}", style="error")
        console.print(
            "下一步：按上方链接查看 Actions 日志；修复后运行 just rollback 撤销本次标签与草稿，"
            "重新提交后再运行 just upload；若只是 gh 未登录导致无法跟踪，可先执行 gh auth login 再运行 just download（会自动等待构建）。",
            style="warning",
        )
        return 1

    console.print(
        "下一步：运行 just download 下载候选工件并生成验收模板；若决定放弃本次发布，运行 just rollback 撤销标签与草稿。",
        style="info",
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-wait", action="store_true", help="推送标签后立即返回，不等待标签构建结果")
    parser.add_argument(
        "--interval", type=int, default=DEFAULT_WAIT_INTERVAL, help="等待构建时的轮询间隔秒数（默认 10）"
    )
    args = parser.parse_args(argv)
    return upload(wait=not args.no_wait, interval=args.interval)


if __name__ == "__main__":
    sys.exit(main())
