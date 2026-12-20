"""触发 GitHub Actions 的 Release 工作流做一次 dry_run（只构建、不发布）。

用途：打 tag 前验证 Python 分发包和 Windows 安装器的构建。
dry_run 只构建并上传 Actions 工件。

为什么是独立脚本且只用标准库：
    justfile 里其它 python 目标走 ``uv run``（项目虚拟环境），但同一个仓库被 Windows
    与 WSL 交替使用时会互相重建 ``.venv``，Windows 侧常因 ``.venv/lib64`` 报警
    失败。这个命令本质上只是一次 HTTP 调用 + 轮询，没有任何三方依赖，因此写成
    纯标准库脚本 + ``uv run --no-project``，两边都稳定可跑。

用法：
    python tools/release/ci_dryrun.py                 触发并跟踪到结束（失败时退出码 1）
    python tools/release/ci_dryrun.py --check         只校验 token 与目标，不真的触发
    python tools/release/ci_dryrun.py --no-watch      触发后立即返回，只打印运行地址
    python tools/release/ci_dryrun.py --ref <分支>    指定分支（默认当前分支）

需要 token：环境变量 GH_TOKEN 或 GITHUB_TOKEN，或者已登录的 gh CLI。
token 需要 actions:write（经典 token 勾选 workflow 即可）。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

GITHUB_API = "https://api.github.com"
FALLBACK_SLUG = "YanMing-lxb/egasp"


def git(*args: str, default: str = "") -> str:
    """执行 git 命令并返回 stdout；失败时返回 default，不抛异常。"""
    try:
        result = subprocess.run(["git", *args], capture_output=True, text=True, errors="replace", check=False)
    except OSError:
        return default
    return result.stdout.strip() if result.returncode == 0 else default


def repo_slug() -> str:
    """从 origin 远程地址解析 owner/repo，解析不出时回落到常量。"""
    url = git("remote", "get-url", "origin")
    match = re.search(r"github\.com[:/]+(.+?)(?:\.git)?$", url)
    return match.group(1) if match else FALLBACK_SLUG


def resolve_token() -> str:
    """取 token：环境变量优先，其次是已登录的 gh CLI。"""
    for name in ("GH_TOKEN", "GITHUB_TOKEN"):
        value = os.environ.get(name, "").strip()
        if value:
            return value
    try:
        result = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, errors="replace", check=False)
    except OSError:
        result = None
    if result is not None and result.returncode == 0 and result.stdout.strip():
        return result.stdout.strip()
    raise SystemExit(
        "未找到 GitHub token：请设置 GH_TOKEN（或 GITHUB_TOKEN），或先执行 gh auth login。\n"
        "token 需要 actions:write 权限（经典 token 勾选 workflow 即可）。"
    )


def api(method: str, path: str, token: str, payload: dict | None = None) -> dict:
    """调用 GitHub REST API；token 只放在请求头，不会写进日志。"""
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(GITHUB_API + path, data=data, method=method)
    request.add_header("Accept", "application/vnd.github+json")
    request.add_header("Authorization", f"Bearer {token}")
    request.add_header("X-GitHub-Api-Version", "2022-11-28")
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise SystemExit(f"GitHub API 调用失败 {exc.code}：{detail}") from exc
    except urllib.error.URLError as exc:
        raise SystemExit(f"无法访问 GitHub API：{exc.reason}") from exc


def list_workflow_runs(slug: str, workflow: str, ref: str, token: str) -> list[dict]:
    """列出指定分支上最近的 workflow_dispatch 运行。"""
    encoded_ref = urllib.parse.quote(ref, safe="")
    path = f"/repos/{slug}/actions/workflows/{workflow}/runs?event=workflow_dispatch&branch={encoded_ref}&per_page=20"
    return api("GET", path, token).get("workflow_runs", [])


def wait_for_run(
    slug: str,
    workflow: str,
    ref: str,
    token: str,
    known_run_ids: set[int],
    interval: int,
    attempts: int = 20,
    expected_sha: str = "",
) -> dict:
    """等刚触发的那次 workflow_dispatch 出现在 runs 列表里。"""
    if not expected_sha:
        raise ValueError("wait_for_run 需要非空的 expected_sha，避免命中历史运行")
    for _ in range(attempts):
        for run in list_workflow_runs(slug, workflow, ref, token):
            if run["id"] in known_run_ids:
                continue
            if run.get("head_sha") != expected_sha:
                continue
            return run
        time.sleep(interval)
    raise SystemExit(f"触发成功但 {attempts * interval}s 内没在 runs 列表里看到本次运行，请到 Actions 页面确认")


def report_jobs(slug: str, run_id: int, token: str) -> bool:
    """打印各 job 结论，有失败返回 False。"""
    jobs = api("GET", f"/repos/{slug}/actions/runs/{run_id}/jobs?per_page=50", token).get("jobs", [])
    ok = True
    for job in jobs:
        conclusion = job.get("conclusion") or "?"
        mark = "[OK]" if conclusion == "success" else ("[--]" if conclusion == "skipped" else "[!!]")
        print(f"  {mark} {job.get('name')} -> {conclusion}")
        if conclusion not in {"success", "skipped"}:
            ok = False
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description="触发 Release 工作流的 dry_run（只构建不发布）")
    parser.add_argument("--workflow", default="Release.yml", help="工作流文件名（默认 Release.yml）")
    parser.add_argument("--ref", default="", help="分支名（默认当前分支）")
    parser.add_argument("--check", action="store_true", help="只校验 token 与目标，不触发")
    parser.add_argument("--no-watch", action="store_true", help="触发后立即返回，不跟踪结果")
    parser.add_argument(
        "--spreadsheet", action=argparse.BooleanOptionalAction, default=True, help="构建并测试 Windows 安装器"
    )
    parser.add_argument("--interval", type=int, default=20, help="跟踪时的轮询间隔秒数（默认 20）")
    args = parser.parse_args()

    ref = args.ref or git("rev-parse", "--abbrev-ref", "HEAD") or "main"
    slug = repo_slug()

    if args.check:
        token = resolve_token()
        api("GET", f"/repos/{slug}/actions/workflows/{args.workflow}", token)
        print(f"[OK] 前置检查通过：{slug} / {args.workflow}（ref={ref}，spreadsheet={args.spreadsheet}）")
        print("下一步：去掉 --check 重新运行 just dryrun 触发远端演练构建。")
        return 0

    token = resolve_token()

    # workflow_dispatch 跑的是远端代码；本地未提交/未推送的改动不会生效。
    if git("status", "--porcelain"):
        raise SystemExit("工作区存在未提交改动，dry_run 验证的是远端提交；请先提交并推送后再运行")
    local = git("rev-parse", "HEAD")
    remote_line = git("ls-remote", "origin", f"refs/heads/{ref}")
    remote = remote_line.split()[0] if remote_line else ""
    if not remote:
        raise SystemExit(f"无法读取 origin/{ref}：请确认分支已推送到远端")
    if local != remote:
        raise SystemExit(f"本地 HEAD ({local or '未知'}) 与 origin/{ref} ({remote}) 不一致，请先 push 或同步后再运行")
    expected_sha = remote

    known_run_ids = (
        set() if args.no_watch else {run["id"] for run in list_workflow_runs(slug, args.workflow, ref, token)}
    )
    print(f"[>] 触发 {slug} 的 {args.workflow}（ref={ref}，dry_run=true，只构建不发布）")
    inputs = {"dry_run": "true", "spreadsheet": str(args.spreadsheet).lower()}
    api("POST", f"/repos/{slug}/actions/workflows/{args.workflow}/dispatches", token, {"ref": ref, "inputs": inputs})

    if args.no_watch:
        print(f"已触发，未跟踪结果：https://github.com/{slug}/actions/workflows/{args.workflow}")
        print("下一步：到 Actions 查看该次运行结果；成功后运行 just upload 创建并推送标签（会自动等待标签构建）。")
        return 0

    run = wait_for_run(
        slug, args.workflow, ref, token, known_run_ids, interval=args.interval, expected_sha=expected_sha
    )
    print(f"运行地址: {run['html_url']}")

    print("等待构建与安装验收结束…")
    while True:
        run = api("GET", f"/repos/{slug}/actions/runs/{run['id']}", token)
        if run["status"] == "completed":
            break
        time.sleep(args.interval)

    print(f"结论: {run['conclusion']}（{run['html_url']}）")
    jobs_ok = report_jobs(slug, run["id"], token)
    if jobs_ok and run["conclusion"] == "success":
        print("下一步：演练通过；确认版本与变更后运行 just upload 创建并推送标签，再运行 just download。")
        return 0
    print("下一步：查看上方运行日志定位失败 job；修复并推送后重新运行 just dryrun。")
    print("        dry_run 不会创建标签、草稿或公开发布，无需清理。")
    return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\n已中断（已触发的那次运行不会因此取消）")
        raise SystemExit(130) from None
    except SystemExit as exc:
        if isinstance(exc.code, str) and exc.code:
            print(exc.code, file=sys.stderr)
            print(
                "下一步：按上方提示处理后重新运行 just dryrun（dry_run 不产生标签或草稿，无需清理）。", file=sys.stderr
            )
            raise SystemExit(1) from None
        raise
