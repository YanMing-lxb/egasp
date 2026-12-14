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


def _patch_common(monkeypatch, calls: list[tuple[str, str]]) -> None:
    monkeypatch.setattr(_MODULE, "resolve_token", lambda: "token")
    monkeypatch.setattr(_MODULE, "repo_slug", lambda: "owner/repo")
    monkeypatch.setattr(_MODULE, "git", lambda *args, default="": "sha" if "rev-parse" in args else "main")
    monkeypatch.setattr(
        _MODULE,
        "api",
        lambda method, path, token, payload=None: calls.append((method, path)) or {},
    )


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
