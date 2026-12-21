"""发布说明必须从 CHANGELOG 的对应版本章节提取。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("changelog_notes", ROOT / "tools" / "release" / "changelog_notes.py")
_module = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(_module)
extract = _module.extract
CHANGELOG = ROOT / "CHANGELOG.md"


def test_extracts_current_version_section() -> None:
    body = extract("v0.3.5", CHANGELOG)
    assert body.startswith("## v0.3.5（2026-12-21）")
    assert "Mixture" in body and "State" in body
    assert "Property" in body and "PhaseStatus" in body
    assert "temperature_unit" in body
    assert "rho, cp, k, mu, h, s" in body
    assert "schema_version=2" in body
    assert "property()" in body and "properties()" in body
    assert "phase_status()" in body and "in_valid_range()" in body
    assert "tools/benchmark_api.py" in body
    assert "rho, cp, h, k, mu, s" not in body
    for stale in ("TP5 0.1.15", "make preview", "MIGRATION-0.1.15"):
        assert stale not in body, stale
    assert "## v0.3.4" not in body
    assert "## 未发布" not in CHANGELOG.read_text(encoding="utf-8")


def test_missing_version_fails() -> None:
    with pytest.raises(ValueError):
        extract("v9.9.9", CHANGELOG)
