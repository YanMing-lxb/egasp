"""发布流程自动等待、下一步指引与 rollback 撤销行为护栏。"""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

from egasp.version import __version__

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / "release" / f"{name}.py")
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


github_release = _load("github_release")
rollback = _load("rollback")
promote = _load("promote")

SLUG = "YanMing-lxb/egasp"
TAG = f"v{__version__}"
SHA = "a" * 40


def _run(**overrides: object) -> dict:
    data = {
        "id": 101,
        "path": github_release.WORKFLOW_PATH,
        "event": "push",
        "head_repository": {"full_name": SLUG},
        "head_sha": SHA,
        "head_branch": TAG,
        "status": "completed",
        "conclusion": "success",
        "html_url": f"https://github.com/{SLUG}/actions/runs/101",
    }
    data.update(overrides)
    return data


def test_resolve_candidate_run_waits_for_active_build(monkeypatch: pytest.MonkeyPatch) -> None:
    responses = [
        {"workflow_runs": [_run(status="in_progress", conclusion=None)]},
        {"workflow_runs": [_run()]},
    ]
    sleeps: list[int] = []

    def fake_api(path: str, **_kwargs: object) -> dict:
        return responses.pop(0)

    monkeypatch.setattr(github_release, "gh_api", fake_api)
    monkeypatch.setattr(github_release.time, "sleep", sleeps.append)
    logs: list[str] = []

    run = github_release.resolve_candidate_run(SLUG, TAG, SHA, wait=True, interval=7, attempts=5, log=logs.append)

    assert run["id"] == 101
    assert sleeps == [7]
    assert any("仍在进行中" in line for line in logs)


def test_resolve_candidate_run_reports_active_build_without_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        github_release, "gh_api", lambda path, **_kwargs: {"workflow_runs": [_run(status="queued", conclusion=None)]}
    )
    with pytest.raises(ValueError, match="仍在进行中"):
        github_release.resolve_candidate_run(SLUG, TAG, SHA, wait=False, attempts=1)


def test_resolve_candidate_run_reports_failed_build_with_jobs(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_api(path: str, **_kwargs: object) -> dict:
        if "/jobs" in path:
            return {"jobs": [{"name": "build-installer", "conclusion": "failure"}]}
        return {"workflow_runs": [_run(id=301, conclusion="failure")]}

    monkeypatch.setattr(github_release, "gh_api", fake_api)
    monkeypatch.setattr(github_release.time, "sleep", lambda _seconds: None)

    with pytest.raises(ValueError, match="未成功") as excinfo:
        github_release.resolve_candidate_run(SLUG, TAG, SHA, wait=True, interval=0, attempts=2)

    message = str(excinfo.value)
    assert "build-installer" in message
    assert f"https://github.com/{SLUG}/actions/runs/101" in message
    assert "just rollback" in message


def _completed(stdout: str = "", stderr: str = "", returncode: int = 0) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=["fake"], returncode=returncode, stdout=stdout, stderr=stderr)


def _identity() -> dict:
    return {"schema": 2, "version": "0.3.4", "commit": SHA}


def _stage_promotion(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *, release: dict | None
) -> list[tuple[str, str | None]]:
    records = tmp_path / "records"
    records.mkdir()
    (records / "office-acceptance.json").write_text("{}", encoding="utf-8")
    (records / "candidate-run.json").write_text(
        json.dumps({"schema": 2, "version": "0.3.4", "commit": SHA, "run_id": 7}), encoding="utf-8"
    )
    calls: list[tuple[str, str | None]] = []

    def fake_api(path: str, *, method: str | None = None, payload: dict | None = None) -> dict | list:
        calls.append((path, method))
        if "/releases/tags/" in path:
            if release is not None and release.get("draft") is False:
                return release
            raise ValueError("gh api 失败：gh: Not Found (HTTP 404)")
        if "/releases?" in path:
            return [release] if release is not None else []
        if path.endswith("/dispatches"):
            assert method == "POST" and payload is not None
            return {}
        raise AssertionError(f"未预期的 API 调用：{path}")

    monkeypatch.setattr(promote, "ROOT_DIR", tmp_path)
    monkeypatch.setattr(promote, "verify_release", lambda *_args: {})
    monkeypatch.setattr(
        promote,
        "find_candidate_run",
        lambda *_args, **_kwargs: {"id": 7, "html_url": f"https://github.com/{SLUG}/actions/runs/7"},
    )
    monkeypatch.setattr(promote, "gh_api", fake_api)
    return calls


def _patch_rollback(
    monkeypatch: pytest.MonkeyPatch,
    *,
    local_sha: str | None,
    remote_sha: str | None,
    release: dict | None,
) -> list[list[str]]:
    calls: list[list[str]] = []

    def fake_run(command: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        if command[:3] == ["git", "rev-list", "-n"]:
            return _completed(stdout=f"{local_sha}\n") if local_sha else _completed(returncode=128, stderr="fatal")
        if command[:2] == ["git", "ls-remote"]:
            return _completed(stdout=f"{remote_sha}\trefs/tags/{TAG}\n" if remote_sha else "")
        if command[:3] == ["gh", "release", "view"]:
            if release is None:
                return _completed(returncode=1, stderr="release not found")
            return _completed(stdout=json.dumps(release))
        return _completed()

    monkeypatch.setattr(rollback, "_run", fake_run)
    return calls


def test_rollback_removes_draft_remote_and_local_tag(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    calls = _patch_rollback(
        monkeypatch,
        local_sha="1" * 40,
        remote_sha="1" * 40,
        release={"isDraft": True, "url": f"https://github.com/{SLUG}/releases/tag/{TAG}"},
    )

    assert rollback.main(["--yes"]) == 0
    out = capsys.readouterr().out
    assert "已撤销" in out
    assert "下一步" in out
    deletes = [command for command in calls if command[0] == "gh" and "delete" in command]
    assert deletes == [["gh", "release", "delete", TAG, "--yes"]]
    assert ["git", "push", "origin", f":refs/tags/{TAG}"] in calls
    assert ["git", "tag", "-d", TAG] in calls
    assert calls.index(["gh", "release", "delete", TAG, "--yes"]) < calls.index(
        ["git", "push", "origin", f":refs/tags/{TAG}"]
    )
    assert calls.index(["git", "push", "origin", f":refs/tags/{TAG}"]) < calls.index(["git", "tag", "-d", TAG])


def test_rollback_cancel_does_not_delete(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    calls = _patch_rollback(monkeypatch, local_sha="1" * 40, remote_sha="1" * 40, release=None)
    monkeypatch.setattr("builtins.input", lambda _prompt: "n")

    assert rollback.main([]) == 0
    out = capsys.readouterr().out
    assert "已取消" in out
    assert not any(command[0] == "gh" and "delete" in command for command in calls)
    assert ["git", "tag", "-d", TAG] not in calls


def test_rollback_check_only_lists_plan(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    calls = _patch_rollback(monkeypatch, local_sha="1" * 40, remote_sha=None, release=None)

    assert rollback.main(["--check"]) == 0
    out = capsys.readouterr().out
    assert "将撤销" in out
    assert "--check" in out
    assert ["git", "tag", "-d", TAG] not in calls


def test_rollback_refuses_published_release(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    calls = _patch_rollback(
        monkeypatch,
        local_sha="1" * 40,
        remote_sha="1" * 40,
        release={"isDraft": False, "url": f"https://github.com/{SLUG}/releases/tag/{TAG}"},
    )

    assert rollback.main(["--yes"]) == 1
    captured = capsys.readouterr()
    assert "拒绝继续" in captured.err
    assert "下一步" in captured.err
    assert not any("delete" in command for command in calls)
    assert ["git", "tag", "-d", TAG] not in calls


def test_rollback_reports_nothing_to_clean(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    _patch_rollback(monkeypatch, local_sha=None, remote_sha=None, release=None)

    assert rollback.main([]) == 0
    out = capsys.readouterr().out
    assert "无需清理" in out
    assert "下一步" in out


def test_promote_finds_draft_release_via_list_after_tag_lookup_404(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys
) -> None:
    calls = _stage_promotion(monkeypatch, tmp_path, release={"tag_name": TAG, "draft": True})

    promote.promote(TAG, SLUG, _identity(), interval=0, watch=False)

    out = capsys.readouterr().out
    assert any(path.endswith("/releases?per_page=100") for path, _ in calls)
    assert "已触发 Release.yml 晋升运行" in out
    assert "已公开" not in out


def test_promote_reports_published_release(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys) -> None:
    _stage_promotion(monkeypatch, tmp_path, release={"tag_name": TAG, "draft": False})

    promote.promote(TAG, SLUG, _identity(), interval=0, watch=False)

    assert "已公开，将复核候选并补齐缺失的 PyPI 文件" in capsys.readouterr().out


def test_promote_rejects_missing_release(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _stage_promotion(monkeypatch, tmp_path, release=None)

    with pytest.raises(ValueError, match="未找到标签"):
        promote.promote(TAG, SLUG, _identity(), interval=0, watch=False)


def test_justfile_exposes_rollback_recipe() -> None:
    text = (ROOT / "justfile").read_text(encoding="utf-8")
    assert "\nrollback *args:\n" in text
    assert "tools/release/rollback.py" in text
    assert "just rollback" in text
