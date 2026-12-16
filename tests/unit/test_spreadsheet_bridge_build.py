"""私有运行时锁定依赖解析的 marker 与版本契约。"""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location("spreadsheet_bridge_build", ROOT / "tools/build/spreadsheet_bridge.py")
assert _SPEC.loader is not None
build = importlib.util.module_from_spec(_SPEC)
_had_cffi = "cffi" in sys.modules
if not _had_cffi:
    # 构建脚本顶部导入 cffi；本组用例只覆盖纯 Python 的锁定依赖解析。
    sys.modules["cffi"] = types.SimpleNamespace(FFI=object)
try:
    _SPEC.loader.exec_module(build)
finally:
    if not _had_cffi:
        sys.modules.pop("cffi", None)


def _fake_distributions(monkeypatch, distributions):
    monkeypatch.setattr(build.importlib.metadata, "distributions", lambda **kwargs: list(distributions))


def test_marker_false_missing_distribution_is_skipped(tmp_path, monkeypatch) -> None:
    _fake_distributions(monkeypatch, [])
    entry = {"name": "colorama", "version": "1.0", "marker": 'sys_platform == "linux"'}
    assert build.resolve_locked_distribution(entry, tmp_path) is None


def test_marker_true_missing_distribution_raises(tmp_path, monkeypatch) -> None:
    _fake_distributions(monkeypatch, [])
    entry = {"name": "numpy", "version": "2.5.5", "marker": 'sys_platform == "win32"'}
    with pytest.raises(ValueError, match="缺少锁定依赖 numpy==2.5.5"):
        build.resolve_locked_distribution(entry, tmp_path)


def test_no_marker_missing_distribution_raises(tmp_path, monkeypatch) -> None:
    _fake_distributions(monkeypatch, [])
    with pytest.raises(ValueError, match="缺少锁定依赖 rich==15.0.0"):
        build.resolve_locked_distribution({"name": "rich", "version": "15.0.0"}, tmp_path)


def test_version_mismatch_reports_found_versions(tmp_path, monkeypatch) -> None:
    _fake_distributions(monkeypatch, [SimpleNamespace(version="14.0.0")])
    with pytest.raises(ValueError, match=r"找到：\['14\.0\.0'\]"):
        build.resolve_locked_distribution({"name": "rich", "version": "15.0.0"}, tmp_path)


def test_matching_distribution_is_returned(tmp_path, monkeypatch) -> None:
    dist = SimpleNamespace(version="15.0.0")
    _fake_distributions(monkeypatch, [dist])
    entry = {"name": "rich", "version": "15.0.0", "marker": 'sys_platform == "win32"'}
    assert build.resolve_locked_distribution(entry, tmp_path) is dist
