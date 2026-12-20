"""ci_dryrun 的 --no-watch 与 --check 行为护栏。"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location("ci_dryrun", ROOT / "tools" / "release" / "ci_dryrun.py")
assert _SPEC.loader is not None
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)


def _fake_git(*args: str, default: str = "") -> str:
    if "status" in args:
        return ""
    if "ls-remote" in args:
        return "sha refs/heads/main"
    if "rev-parse" in args:
        return "sha"
    return "main"


def _patch_common(monkeypatch, calls: list[tuple[str, str]]) -> None:
    monkeypatch.setattr(_MODULE, "resolve_token", lambda: "token")
    monkeypatch.setattr(_MODULE, "repo_slug", lambda: "owner/repo")
    monkeypatch.setattr(_MODULE, "git", _fake_git)
    monkeypatch.setattr(
        _MODULE,
        "api",
        lambda method, path, token, payload=None: calls.append((method, path)) or {},
    )


def _patch_run(monkeypatch, *, conclusion: str, job_conclusion: str) -> None:
    run = {
        "id": 5,
        "html_url": "https://github.com/owner/repo/actions/runs/5",
        "status": "completed",
        "conclusion": conclusion,
    }

    def fake_api(method: str, path: str, token: str, payload: dict | None = None) -> dict:
        if "/jobs" in path:
            return {"jobs": [{"name": "build-package", "conclusion": job_conclusion}]}
        return run

    monkeypatch.setattr(_MODULE, "wait_for_run", lambda *args, **kwargs: run)
    monkeypatch.setattr(_MODULE, "api", fake_api)


def test_main_prints_next_step_on_success(monkeypatch, capsys) -> None:
    _patch_common(monkeypatch, [])
    _patch_run(monkeypatch, conclusion="success", job_conclusion="success")
    monkeypatch.setattr(sys, "argv", ["ci_dryrun.py", "--ref", "main"])

    assert _MODULE.main() == 0
    out = capsys.readouterr().out
    assert "下一步" in out
    assert "just upload" in out


def test_main_prints_next_step_on_failure(monkeypatch, capsys) -> None:
    _patch_common(monkeypatch, [])
    _patch_run(monkeypatch, conclusion="failure", job_conclusion="failure")
    monkeypatch.setattr(sys, "argv", ["ci_dryrun.py", "--ref", "main"])

    assert _MODULE.main() == 1
    out = capsys.readouterr().out
    assert "下一步" in out
    assert "just dryrun" in out


def test_no_watch_does_not_poll(monkeypatch, capsys) -> None:
    calls: list[tuple[str, str]] = []
    _patch_common(monkeypatch, calls)
    monkeypatch.setattr(sys, "argv", ["ci_dryrun.py", "--no-watch", "--ref", "main"])
    monkeypatch.setattr(_MODULE, "wait_for_run", lambda *args, **kwargs: pytest.fail("--no-watch 不应进入轮询"))

    assert _MODULE.main() == 0
    assert any(method == "POST" and path.endswith("/dispatches") for method, path in calls)
    assert "未跟踪结果" in capsys.readouterr().out


def test_check_only_gets_workflow(monkeypatch, capsys) -> None:
    calls: list[tuple[str, str]] = []
    _patch_common(monkeypatch, calls)
    monkeypatch.setattr(sys, "argv", ["ci_dryrun.py", "--check", "--ref", "main"])

    assert _MODULE.main() == 0
    assert calls == [("GET", "/repos/owner/repo/actions/workflows/Release.yml")]
    assert "前置检查通过" in capsys.readouterr().out


def test_wait_for_run_ignores_known_or_wrong_sha(monkeypatch) -> None:
    runs = [
        {"id": 1, "created_at": "2026-01-01T12:00:00Z", "head_sha": "sha"},
        {"id": 2, "created_at": "2026-01-01T12:00:01Z", "head_sha": "other"},
        {"id": 3, "created_at": "2026-01-01T12:00:02Z", "head_sha": "sha"},
    ]
    monkeypatch.setattr(_MODULE, "api", lambda *args, **kwargs: {"workflow_runs": runs})
    monkeypatch.setattr(_MODULE.time, "sleep", lambda _seconds: None)
    run = _MODULE.wait_for_run(
        "owner/repo", "Release.yml", "main", "token", {1}, interval=0, attempts=1, expected_sha="sha"
    )
    assert run["id"] == 3


def test_wait_for_run_requires_expected_sha(monkeypatch) -> None:
    monkeypatch.setattr(_MODULE, "api", lambda *args, **kwargs: pytest.fail("缺少 expected_sha 不应发起请求"))
    with pytest.raises(ValueError):
        _MODULE.wait_for_run(
            "owner/repo",
            "Release.yml",
            "main",
            "token",
            set(),
            interval=0,
            attempts=1,
            expected_sha="",
        )


def test_main_aborts_when_worktree_dirty(monkeypatch) -> None:
    monkeypatch.setattr(_MODULE, "resolve_token", lambda: "token")
    monkeypatch.setattr(_MODULE, "repo_slug", lambda: "owner/repo")
    monkeypatch.setattr(_MODULE, "git", lambda *args, default="": " M README.md" if "status" in args else "sha")
    monkeypatch.setattr(_MODULE, "api", lambda *args, **kwargs: pytest.fail("脏工作区不应触发 workflow"))
    monkeypatch.setattr(sys, "argv", ["ci_dryrun.py", "--ref", "main"])
    with pytest.raises(SystemExit, match="未提交改动"):
        _MODULE.main()


def test_main_aborts_when_head_not_pushed(monkeypatch) -> None:
    def fake_git(*args: str, default: str = "") -> str:
        if "status" in args:
            return ""
        if "ls-remote" in args:
            return "remote-sha refs/heads/main"
        return "local-sha"

    monkeypatch.setattr(_MODULE, "resolve_token", lambda: "token")
    monkeypatch.setattr(_MODULE, "repo_slug", lambda: "owner/repo")
    monkeypatch.setattr(_MODULE, "git", fake_git)
    monkeypatch.setattr(_MODULE, "api", lambda *args, **kwargs: pytest.fail("未推送提交不应触发 workflow"))
    monkeypatch.setattr(sys, "argv", ["ci_dryrun.py", "--ref", "main"])
    with pytest.raises(SystemExit, match="不一致"):
        _MODULE.main()
