"""校验本地候选资产与 Office 验收记录，并触发 Release.yml 手动晋升发布。"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import ROOT_DIR  # noqa: E402

from release.github_release import (  # noqa: E402
    WORKFLOW_PATH,
    current_tag,
    ensure_clean_worktree,
    find_candidate_run,
    gh_api,
    repo_slug,
)
from release.manifest import identity, read_json, verify_release  # noqa: E402


def find_release(slug: str, tag: str) -> dict:
    """查找标签对应的 Release（含未公开草稿）。

    GitHub REST 的 /releases/tags/{tag} 只返回已公开 Release，草稿会得到 404，
    因此失败时回退到列表接口（已登录且有仓库权限时列表包含草稿）。
    """
    try:
        return gh_api(f"repos/{slug}/releases/tags/{tag}")
    except ValueError:
        releases = gh_api(f"repos/{slug}/releases?per_page=100")
        for release in releases if isinstance(releases, list) else []:
            if release.get("tag_name") == tag:
                return release
        raise


def _dispatch_runs(slug: str) -> list[dict]:
    data = gh_api(f"repos/{slug}/actions/workflows/Release.yml/runs?event=workflow_dispatch&per_page=50")
    return data.get("workflow_runs", [])


def _wait_for_dispatch_run(slug: str, head_sha: str, known_ids: set[int], interval: int) -> dict:
    for _ in range(30):
        for run in _dispatch_runs(slug):
            if int(run.get("id", 0)) in known_ids:
                continue
            if (
                run.get("event") == "workflow_dispatch"
                and run.get("head_sha") == head_sha
                and run.get("path") == WORKFLOW_PATH
            ):
                return run
        time.sleep(interval)
    raise ValueError(f"已触发工作流，但未在等待时间内定位本次运行；请前往 https://github.com/{slug}/actions 确认")


def _wait_for_completion(slug: str, run: dict, interval: int, max_attempts: int = 180) -> tuple[dict, list[dict]]:
    for _ in range(max_attempts):
        detail = gh_api(f"repos/{slug}/actions/runs/{run['id']}")
        if detail.get("status") == "completed":
            jobs = gh_api(f"repos/{slug}/actions/runs/{run['id']}/jobs?per_page=50").get("jobs", [])
            return detail, jobs
        time.sleep(interval)
    raise ValueError(f"晋升运行仍在进行中，请到 Actions 查看：{run.get('html_url', '')}")


def _report_jobs(jobs: list[dict]) -> bool:
    ok = True
    for job in jobs:
        conclusion = job.get("conclusion") or "?"
        mark = "[OK]" if conclusion == "success" else ("[--]" if conclusion == "skipped" else "[!!]")
        print(f"  {mark} {job.get('name')} -> {conclusion}")
        if conclusion not in {"success", "skipped"}:
            ok = False
    return ok


def promote(tag: str, slug: str, expected: dict, *, interval: int, watch: bool) -> dict:
    records = ROOT_DIR / "records"
    assets = ROOT_DIR / "assets"
    acceptance_path = records / "office-acceptance.json"
    meta_path = records / "candidate-run.json"

    if not acceptance_path.is_file():
        raise ValueError(
            "缺少 records/office-acceptance.json；请先运行 just download，并完成 Excel/WPS 真机验收后再晋升"
        )
    if not meta_path.is_file():
        raise ValueError("缺少 records/candidate-run.json；请先运行 just download 获取候选运行记录")

    meta = read_json(meta_path)
    if (
        meta.get("schema") != 2
        or meta.get("version") != expected["version"]
        or meta.get("commit") != expected["commit"]
        or not isinstance(meta.get("run_id"), int)
    ):
        raise ValueError("records/candidate-run.json 与当前版本/提交不一致；请重新运行 just download")

    try:
        verify_release(assets, records, expected)
    except (ValueError, KeyError, OSError, TypeError) as exc:
        raise ValueError(f"本地候选资产或验收记录未通过校验：{exc}") from exc

    run = find_candidate_run(slug, tag, expected["commit"], run_id=meta["run_id"])
    try:
        release = find_release(slug, tag)
    except ValueError as exc:
        raise ValueError(
            f"未找到标签 {tag} 的草稿 Release；请确认 just upload 后 Release 工作流已成功生成草稿（{exc}）"
        ) from exc
    if release.get("draft") is not True:
        print(f"提示：Release {tag} 已公开，将复核候选并补齐缺失的 PyPI 文件。")

    acceptance_text = acceptance_path.read_text(encoding="utf-8")
    known_ids: set[int] = set()
    if watch:
        known_ids = {int(item.get("id", 0)) for item in _dispatch_runs(slug)}

    payload = {
        "ref": tag,
        "inputs": {
            "dry_run": "false",
            "spreadsheet": "true",
            "candidate_run_id": str(run["id"]),
            "office_acceptance": acceptance_text,
        },
    }
    try:
        gh_api(f"repos/{slug}/actions/workflows/Release.yml/dispatches", method="POST", payload=payload)
    except ValueError as exc:
        raise ValueError(f"触发 Release.yml 晋升运行失败（需要 actions:write 权限的 gh 登录）：{exc}") from exc

    print(f"已触发 Release.yml 晋升运行：tag={tag}，候选运行 #{run['id']}（{run.get('html_url', '')}）")
    if not watch:
        print(f"请在 Actions 查看：https://github.com/{slug}/actions/workflows/Release.yml")
        return {}

    new_run = _wait_for_dispatch_run(slug, expected["commit"], known_ids, interval)
    print(f"晋升运行地址：{new_run.get('html_url', '')}")
    print("等待复核、公开草稿与 PyPI 发布结束…")
    detail, jobs = _wait_for_completion(slug, new_run, interval)
    print(f"结论：{detail.get('conclusion')}（{new_run.get('html_url', '')}）")
    jobs_ok = _report_jobs(jobs)
    if detail.get("conclusion") != "success" or not jobs_ok:
        raise ValueError(f"晋升运行未成功，请查看日志：{new_run.get('html_url', '')}")
    return detail


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interval", type=int, default=10, help="跟踪运行时的轮询间隔秒数（默认 10）")
    parser.add_argument("--no-watch", action="store_true", help="触发后立即返回，不跟踪运行结果")
    args = parser.parse_args(argv)

    try:
        ensure_clean_worktree()
        tag = current_tag()
        slug = repo_slug()
        expected = identity()
        promote(tag, slug, expected, interval=args.interval, watch=not args.no_watch)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        print(
            "下一步：按上方日志链接排查失败 job；修复后重新运行 just promote（已公开的 Release 只会补齐缺失文件）。",
            file=sys.stderr,
        )
        print(
            "        若草稿尚未公开且决定放弃本次发布，运行 just rollback 可撤销本地/远端标签并删除草稿 Release。",
            file=sys.stderr,
        )
        return 1
    print(f"✓ {tag} 晋升发布完成。")
    if args.no_watch:
        print("下一步：等待远端运行结束后，在 GitHub Release 与 PyPI 核对发布结果。")
    else:
        print("下一步：在 GitHub Release 与 PyPI 核对发布结果；如需复核本地安装，可运行 just inswhl --check。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
