"""发布自动化辅助：候选运行校验与下载防覆盖守卫。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("github_release", ROOT / "tools" / "release" / "github_release.py")
assert _spec.loader is not None
github_release = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(github_release)

_fetch_spec = importlib.util.spec_from_file_location("fetch_release", ROOT / "tools" / "release" / "fetch_release.py")
assert _fetch_spec.loader is not None
fetch_release = importlib.util.module_from_spec(_fetch_spec)
_fetch_spec.loader.exec_module(fetch_release)

SLUG = "YanMing-lxb/egasp"
TAG = "v0.3.4"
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
        "html_url": "https://github.com/YanMing-lxb/egasp/actions/runs/101",
    }
    data.update(overrides)
    return data


def test_validate_candidate_run_accepts_expected_run() -> None:
    github_release.validate_candidate_run(_run(), SLUG, TAG, SHA)


@pytest.mark.parametrize(
    "override",
    [
        {"event": "workflow_dispatch"},
        {"head_sha": "b" * 40},
        {"head_branch": "main"},
        {"conclusion": "failure"},
        {"head_repository": {"full_name": "someone/fork"}},
        {"path": ".github/workflows/CI.yml"},
    ],
)
def test_validate_candidate_run_rejects_mismatch(override: dict) -> None:
    with pytest.raises(ValueError):
        github_release.validate_candidate_run(_run(**override), SLUG, TAG, SHA)


def test_find_candidate_run_selects_latest_matching_run(monkeypatch: pytest.MonkeyPatch) -> None:
    runs = [
        _run(id=99, head_sha="b" * 40),
        _run(id=101),
        _run(id=105),
        _run(id=106, conclusion="failure"),
    ]
    monkeypatch.setattr(github_release, "gh_api", lambda path: {"workflow_runs": runs})
    assert github_release.find_candidate_run(SLUG, TAG, SHA)["id"] == 105


def test_fetch_release_refuses_nonempty_records(tmp_path: Path) -> None:
    records = tmp_path / "records"
    records.mkdir()
    (records / "office-acceptance.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="已有文件"):
        fetch_release._ensure_empty_target(records)


def test_just_default_recipe_precedes_private_release_banner() -> None:
    text = (ROOT / "justfile").read_text(encoding="utf-8")
    assert text.index("\ndefault:\n") < text.index("\n_release_banner ")
