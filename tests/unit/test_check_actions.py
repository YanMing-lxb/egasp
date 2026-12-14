"""GitHub Actions 引用扫描回归：行内 ``- uses:`` 不能被漏掉。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location("check_actions", ROOT / "tools" / "release" / "check_actions.py")
assert _SPEC.loader is not None
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)


def test_parse_uses_accepts_list_item(tmp_path: Path) -> None:
    workflow = tmp_path / "ci.yml"
    workflow.write_text(
        "steps:\n"
        "  - uses: actions/checkout@v7\n"
        "  - uses: astral-sh/setup-uv@v10.4.2\n"
        "  - uses: ./.github/actions/local\n"
        "  - uses: docker://alpine:3\n",
        encoding="utf-8",
    )
    refs = _MODULE.parse_uses(workflow)
    assert [(slug, ref) for slug, ref, _, _ in refs] == [
        ("actions/checkout", "v7"),
        ("astral-sh/setup-uv", "v10.4.2"),
    ]


def test_branch_ref_is_not_reported_as_semver_outdated() -> None:
    status, note = _MODULE.classify("release/v1", "v1.14.3")
    assert status == "branch"
    assert "分支跟踪" in note


def test_latest_tag_picks_semver_max_when_no_release(monkeypatch) -> None:
    tags = [
        {"name": "v0.3.4"},
        {"name": "v0.10.0"},
        {"name": "v0.2.9"},
        {"name": "legacy"},
    ]

    def fake_api_get(path: str, token: str | None):
        return [] if "releases/latest" in path else tags

    monkeypatch.setattr(_MODULE, "api_get", fake_api_get)
    assert _MODULE.latest_tag("some/action", None) == "v0.10.0"


def test_collect_references_scans_workflow_and_action_dirs(tmp_path: Path, monkeypatch) -> None:
    workflow_dir = tmp_path / "workflows"
    action_dir = tmp_path / "actions"
    workflow_dir.mkdir()
    action_dir.mkdir()
    (workflow_dir / "ci.yml").write_text("steps:\n  - uses: actions/checkout@v7\n", encoding="utf-8")
    (action_dir / "setup").mkdir()
    (action_dir / "setup" / "action.yml").write_text(
        "runs:\n  using: composite\n  steps:\n    - uses: actions/setup-python@v6\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(_MODULE, "WORKFLOW_DIR", workflow_dir)
    monkeypatch.setattr(_MODULE, "ACTION_DIR", action_dir)

    used = _MODULE.collect_references()
    assert used["actions/checkout"]["v7"]
    assert used["actions/setup-python"]["v6"]
