"""自动下载候选工件与草稿资产，校验哈希并生成 Office 真机验收模板。"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import ROOT_DIR  # noqa: E402

from release.github_release import (  # noqa: E402
    DEFAULT_WAIT_INTERVAL,
    current_tag,
    ensure_clean_worktree,
    repo_slug,
    resolve_candidate_run,
    run_gh,
)
from release.manifest import identity, make_office_template, verify_candidate, write_json  # noqa: E402


def _ensure_empty_target(path: Path) -> None:
    if path.exists():
        if not path.is_dir():
            raise ValueError(f"{path.name} 不是目录：{path}")
        if any(path.iterdir()):
            raise ValueError(
                f"{path.name}/ 已有文件（上次发布遗留的候选或验收记录）；确认放弃旧记录可运行 just clean，"
                "否则请先手动移走后重试"
            )


def _flatten_nested(directory: Path, expected_file: str) -> None:
    """兼容 artifact 解压后多一层目录的情况。"""
    if (directory / expected_file).exists():
        return
    nested = directory / directory.name
    if (nested / expected_file).exists():
        for item in nested.iterdir():
            shutil.move(str(item), str(directory / item.name))
        nested.rmdir()


def download(
    tag: str,
    run_id: int | None,
    slug: str,
    expected: dict,
    *,
    wait: bool = True,
    interval: int = DEFAULT_WAIT_INTERVAL,
) -> dict:
    records = ROOT_DIR / "records"
    assets = ROOT_DIR / "assets"
    _ensure_empty_target(records)
    _ensure_empty_target(assets)

    run = resolve_candidate_run(slug, tag, expected["commit"], run_id=run_id, wait=wait, interval=interval)

    temp_root = Path(tempfile.mkdtemp(prefix=".release-download-", dir=ROOT_DIR))
    temp_records = temp_root / "records"
    temp_assets = temp_root / "assets"
    temp_records.mkdir()
    temp_assets.mkdir()
    try:
        run_gh(
            [
                "run",
                "download",
                str(run["id"]),
                "--name",
                "release-candidate",
                "--dir",
                str(temp_records),
                "--repo",
                slug,
            ]
        )
        _flatten_nested(temp_records, "candidate.json")
        run_gh(["release", "download", tag, "--dir", str(temp_assets), "--repo", slug])
        verify_candidate(temp_assets, temp_records, expected)
        write_json(
            temp_records / "candidate-run.json",
            {
                "schema": 2,
                "version": expected["version"],
                "commit": expected["commit"],
                "run_id": int(run["id"]),
                "run_url": run.get("html_url", ""),
            },
        )
        make_office_template(temp_assets, temp_records, expected)

        for target in (records, assets):
            if target.exists():
                target.rmdir()
        shutil.move(str(temp_records), str(records))
        shutil.move(str(temp_assets), str(assets))
    finally:
        shutil.rmtree(temp_root, ignore_errors=True)
    return run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", type=int, default=None, help="指定 tag 构建运行 ID；默认自动查找成功运行")
    parser.add_argument("--no-wait", action="store_true", help="标签构建仍在进行时立即报错退出，不自动等待")
    parser.add_argument(
        "--interval", type=int, default=DEFAULT_WAIT_INTERVAL, help="自动等待时的轮询间隔秒数（默认 10）"
    )
    args = parser.parse_args(argv)

    try:
        ensure_clean_worktree()
        tag = current_tag()
        slug = repo_slug()
        expected = identity()
        run = download(tag, args.run_id, slug, expected, wait=not args.no_wait, interval=args.interval)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        print(
            "下一步：按上方提示处理后重新运行 just download（默认会自动等待进行中的标签构建直到出结果）。",
            file=sys.stderr,
        )
        print(
            "        若决定放弃本次发布，运行 just rollback 可撤销本地/远端标签并删除未公开的草稿 Release。",
            file=sys.stderr,
        )
        return 1

    print(f"✓ 已下载 {tag} 候选工件与草稿资产（运行 #{run['id']}：{run.get('html_url', '')}）")
    print("  records/：candidate.json、candidate-run.json、office-acceptance.json")
    print("  assets/：wheel、sdist、Windows 安装器（哈希已按候选清单校验）")
    print("下一步：用 assets/ 中的同一份 EXE 完成 Excel 单装、WPS 单装和双宿主真机验收，")
    print("        填写 records/office-acceptance.json 中的宿主版本和各项 checks，然后运行 just promote。")
    print("        若验收未通过需放弃本次发布，运行 just rollback 可撤销本地/远端标签并删除草稿 Release。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
