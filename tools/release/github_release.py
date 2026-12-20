"""发布辅助脚本共用的 git / gh 操作：标签校验、候选运行定位与 GitHub API 调用。"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import ROOT_DIR, __version__  # noqa: E402

WORKFLOW_PATH = ".github/workflows/Release.yml"
DEFAULT_WAIT_INTERVAL = 10
DEFAULT_WAIT_ATTEMPTS = 180


def git(*args: str) -> str:
    """在仓库根目录执行 git，失败时抛出带中文说明的 ValueError。"""
    result = subprocess.run(
        ["git", *args],
        cwd=ROOT_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or f"exit={result.returncode}"
        raise ValueError(f"git {' '.join(args)} 失败：{detail}")
    return result.stdout.strip()


def ensure_clean_worktree() -> None:
    status = git("status", "--porcelain")
    if status:
        raise ValueError("工作区存在未提交或未跟踪改动，请先提交、清理后再继续")


def repo_slug() -> str:
    url = git("remote", "get-url", "origin")
    match = re.search(r"github\.com[:/]+(.+?)(?:\.git)?$", url)
    if not match:
        raise ValueError(f"无法从 origin 地址解析 GitHub 仓库：{url}")
    return match.group(1)


def current_tag() -> str:
    """返回当前版本对应标签，并确保本地标签存在且正好指向 HEAD。"""
    tag = f"v{__version__}"
    try:
        tag_sha = git("rev-list", "-n", "1", tag)
    except ValueError as exc:
        raise ValueError(f"本地缺少标签 {tag}，请先完成 just upload 并推送标签") from exc
    head_sha = git("rev-parse", "HEAD")
    if tag_sha != head_sha:
        raise ValueError(f"当前 HEAD（{head_sha[:12]}）与标签 {tag}（{tag_sha[:12]}）不一致，请检出标签提交后再继续")
    return tag


def run_gh(args: list[str], *, input_text: str | None = None) -> str:
    """调用 gh CLI，统一处理缺失、未登录与命令失败。"""
    try:
        result = subprocess.run(
            ["gh", *args],
            input=input_text,
            cwd=ROOT_DIR,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except FileNotFoundError as exc:
        raise ValueError("未找到 gh 命令，请先安装 GitHub CLI 并执行 gh auth login") from exc
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or f"exit={result.returncode}"
        if "401" in detail or "authentication" in detail.lower() or "auth login" in detail.lower():
            detail += "（请先执行 gh auth login）"
        raise ValueError(f"gh {' '.join(args)} 失败：{detail}")
    return result.stdout.strip()


def gh_api(path: str, *, method: str | None = None, payload: dict | None = None) -> dict:
    args = ["api", path]
    if method is not None:
        args += ["--method", method]
    input_text = None
    if payload is not None:
        args += ["--input", "-"]
        input_text = json.dumps(payload, ensure_ascii=False)
    output = run_gh(args, input_text=input_text)
    return json.loads(output) if output else {}


def _base_mismatches(run: dict, slug: str, tag: str, head_sha: str) -> list[str]:
    """检查运行是否属于本仓库同标签提交的 tag push 构建（不含成功状态）。"""
    repo = (run.get("head_repository") or {}).get("full_name")
    checks = {
        "工作流路径": run.get("path") == WORKFLOW_PATH,
        "触发事件为 tag push": run.get("event") == "push",
        "仓库一致": repo == slug,
        "提交一致": run.get("head_sha") == head_sha,
        "标签一致": run.get("head_branch") == tag,
    }
    return [name for name, ok in checks.items() if not ok]


def validate_candidate_run(run: dict, slug: str, tag: str, head_sha: str) -> None:
    """复核候选运行确实是本仓库同标签提交的成功 tag 构建。"""
    repo = (run.get("head_repository") or {}).get("full_name")
    status = run.get("status")
    conclusion = run.get("conclusion")
    checks = {
        "工作流路径": run.get("path") == WORKFLOW_PATH,
        "触发事件为 tag push": run.get("event") == "push",
        "仓库一致": repo == slug,
        "提交一致": run.get("head_sha") == head_sha,
        "标签一致": run.get("head_branch") == tag,
        "运行已成功": conclusion == "success",
    }
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        raise ValueError(
            f"候选运行 #{run.get('id', '未知')} 校验失败（{'、'.join(failed)}）；"
            f"status={status or '未知'}，conclusion={conclusion or '未知'}"
        )


def run_jobs(slug: str, run_id: int) -> list[dict]:
    """读取指定运行的 job 列表。"""
    return gh_api(f"repos/{slug}/actions/runs/{run_id}/jobs?per_page=50").get("jobs", [])


def report_run_jobs(slug: str, run_id: int, *, log: Callable[[str], None] = print) -> bool:
    """打印指定运行的各 job 结论；存在失败 job 时返回 False。"""
    ok = True
    for job in run_jobs(slug, run_id):
        conclusion = job.get("conclusion") or "?"
        mark = "[OK]" if conclusion == "success" else ("[--]" if conclusion == "skipped" else "[!!]")
        log(f"  {mark} {job.get('name')} -> {conclusion}")
        if conclusion not in {"success", "skipped"}:
            ok = False
    return ok


def _failed_job_names(slug: str, run_id: int) -> list[str]:
    try:
        jobs = run_jobs(slug, run_id)
    except ValueError:
        return []
    return [str(job.get("name", "?")) for job in jobs if job.get("conclusion") not in {None, "success", "skipped"}]


def _tag_runs(slug: str) -> list[dict]:
    path = f"repos/{slug}/actions/workflows/Release.yml/runs?event=push&per_page=50"
    return gh_api(path).get("workflow_runs", [])


def resolve_candidate_run(
    slug: str,
    tag: str,
    head_sha: str,
    run_id: int | None = None,
    *,
    wait: bool = True,
    interval: int = DEFAULT_WAIT_INTERVAL,
    attempts: int = DEFAULT_WAIT_ATTEMPTS,
    log: Callable[[str], None] = print,
) -> dict:
    """按运行 ID 或标签成功构建记录定位候选运行。

    wait=True 时，若标签构建仍在排队/运行，会持续轮询直到出结果（成功返回；
    失败抛出带运行链接与失败 job 的 ValueError）；若尚未看到运行，也会等待工作流触发。
    """
    if run_id is not None:
        run = gh_api(f"repos/{slug}/actions/runs/{run_id}")
        validate_candidate_run(run, slug, tag, head_sha)
        return run

    max_attempts = max(attempts, 1)
    last_active_id: int | None = None
    for attempt in range(max_attempts):
        matching = [run for run in _tag_runs(slug) if not _base_mismatches(run, slug, tag, head_sha)]
        active = [run for run in matching if run.get("status") != "completed"]
        if active:
            newest = max(active, key=lambda item: int(item.get("id", 0)))
            newest_id = int(newest.get("id", 0))
            url = newest.get("html_url", "")
            if not wait:
                raise ValueError(
                    f"标签 {tag} 的 Release 构建仍在进行中（{newest.get('status') or '未知'}）：{url or '请到 Actions 查看'}；"
                    "请稍后重新运行 just download"
                )
            if last_active_id != newest_id:
                log(f"标签 {tag} 的 Release 构建仍在进行中（{newest.get('status') or '未知'}）：{url}")
                log("等待构建结束…（失败会立即给出日志链接与失败 job）")
                last_active_id = newest_id
            if attempt + 1 < max_attempts:
                time.sleep(interval)
            continue

        successes = [run for run in matching if run.get("conclusion") == "success"]
        if successes:
            return max(successes, key=lambda item: int(item.get("id", 0)))

        if matching:
            newest = max(matching, key=lambda item: int(item.get("id", 0)))
            url = newest.get("html_url", "")
            failed = _failed_job_names(slug, int(newest.get("id", 0)))
            detail = f"，失败 job：{'、'.join(failed)}" if failed else ""
            raise ValueError(
                f"标签 {tag} 的 Release 构建未成功（conclusion={newest.get('conclusion') or '未知'}{detail}）："
                f"{url or '请到 Actions 查看'}；请查看日志修复后重试，或运行 just rollback 撤销标签与草稿"
            )

        if wait and attempt + 1 < max_attempts:
            if last_active_id != 0:
                log(f"尚未看到标签 {tag} 的 Release 构建运行，等待工作流触发…")
                last_active_id = 0
            time.sleep(interval)
            continue
        raise ValueError(
            f"未找到标签 {tag} 对应的成功 Release 构建运行；"
            "请确认标签已推送且 Actions 构建完成，或通过 --run-id 指定运行 ID"
        )

    raise ValueError(
        f"等待标签 {tag} 的 Release 构建超时；请到 Actions 页面确认："
        f"https://github.com/{slug}/actions/workflows/Release.yml"
    )


def find_candidate_run(slug: str, tag: str, head_sha: str, run_id: int | None = None) -> dict:
    """按运行 ID 或标签成功构建记录定位候选运行（不等待进行中的构建）。"""
    return resolve_candidate_run(slug, tag, head_sha, run_id, wait=False, attempts=1)
