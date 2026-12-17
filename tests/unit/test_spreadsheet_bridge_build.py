"""私有运行时锁定依赖解析的 marker 与版本契约。"""

from __future__ import annotations

import importlib.util
import sys
import types
import zipfile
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


def test_runtime_filenames_derive_from_python_version_file() -> None:
    spec = importlib.util.spec_from_file_location("python_runtime_shared", ROOT / "tools/shared/python_runtime.py")
    assert spec is not None and spec.loader is not None
    runtime = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runtime)
    expected = (ROOT / ".python-version").read_text(encoding="utf-8").strip()
    major, minor = expected.split(".")[:2]
    tag = f"python{major}{minor}"
    assert runtime.PYTHON_VERSION == expected
    assert runtime.PYTHON_DLL == f"{tag}.dll"
    assert runtime.PYTHON_ZIP == f"{tag}.zip"
    assert runtime.PYTHON_LIB == f"{tag}.lib"
    assert runtime.PYTHON_PTH == f"{tag}._pth"


def test_build_sources_do_not_hardcode_python_runtime_name() -> None:
    targets = [
        *sorted((ROOT / "tools/build").glob("*.py")),
        *sorted((ROOT / "tools/build").glob("*.c")),
        *sorted((ROOT / "tools/build").glob("*.ps1")),
        *sorted((ROOT / "addin").glob("*.bas")),
        *sorted((ROOT / ".github/workflows").glob("*.yml")),
    ]
    for path in targets:
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert "python315" not in text, path.relative_to(ROOT)
        assert "3.15.2" not in text, path.relative_to(ROOT)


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


def _fake_distribution(tmp_path: Path, name: str, files: list[str]) -> SimpleNamespace:
    root = tmp_path / "source"
    for relative in files:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")
    return SimpleNamespace(
        metadata={"Name": name},
        files=files,
        locate_file=lambda entry: root / entry,
    )


def test_skipped_distributions_are_not_copied(tmp_path) -> None:
    for name, relative in (
        ("rich", "rich/__init__.py"),
        ("pygments", "pygments/__init__.py"),
        ("markdown-it-py", "markdown_it/__init__.py"),
        ("mdurl", "mdurl/__init__.py"),
    ):
        destination = tmp_path / f"out-{name}"
        destination.mkdir()
        build.copy_distribution(_fake_distribution(tmp_path, name, [relative]), destination)
        copied = destination / relative
        assert copied.exists() is (name == "rich")


def test_numpy_dev_and_unused_parts_are_not_copied(tmp_path) -> None:
    files = [
        "numpy/__init__.py",
        "numpy/__init__.pyi",
        "numpy/_core/_multiarray_umath.cp315-win_amd64.pyd",
        "numpy/_core/tests/test_core.py",
        "numpy/_core/include/numpy/arrayobject.h",
        "numpy/typing/__init__.py",
        "numpy/testing/__init__.py",
        "numpy/f2py/__init__.py",
        "numpy/random/__init__.py",
        "numpy/polynomial/__init__.py",
        "numpy/fft/__init__.py",
        "numpy/ma/__init__.py",
        "numpy/conftest.py",
    ]
    destination = tmp_path / "out"
    destination.mkdir()
    build.copy_distribution(_fake_distribution(tmp_path, "numpy", files), destination)
    copied = {path.relative_to(destination).as_posix() for path in destination.rglob("*") if path.is_file()}
    assert copied == {
        "numpy/__init__.py",
        "numpy/_core/_multiarray_umath.cp315-win_amd64.pyd",
    }


def test_runtime_members_keep_required_files_and_drop_unused_extensions() -> None:
    members = [
        "python315.dll",
        "python315.zip",
        "python.exe",
        "sqlite3.dll",
        "libcrypto-3.dll",
        "_ssl.pyd",
        "vcruntime140.dll",
    ]
    assert build.runtime_members(members) == ["python315.dll", "python315.zip", "vcruntime140.dll"]


def test_stdlib_archive_pruning_keeps_runtime_modules(tmp_path) -> None:
    archive = tmp_path / "python315.zip"
    names = [
        "inspect.pyc",
        "dis.pyc",
        "pydoc.pyc",
        "difflib.pyc",
        "encodings/utf_8.pyc",
        "profiling/sampling/__init__.pyc",
        "pydoc_data/topics.pyc",
        "asyncio/__init__.pyc",
        "ssl.pyc",
    ]
    with zipfile.ZipFile(archive, "w") as zf:
        for name in names:
            zf.writestr(name, b"x")
    removed = build.prune_stdlib_archive(archive)
    with zipfile.ZipFile(archive) as zf:
        remaining = set(zf.namelist())
    assert removed == len(names) - len(remaining)
    assert {"inspect.pyc", "dis.pyc", "encodings/utf_8.pyc"} <= remaining
    assert {
        "pydoc.pyc",
        "difflib.pyc",
        "profiling/sampling/__init__.pyc",
        "pydoc_data/topics.pyc",
        "asyncio/__init__.pyc",
        "ssl.pyc",
    }.isdisjoint(remaining)
