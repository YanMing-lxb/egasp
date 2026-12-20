"""表格载荷校验：整包清单必须与仓库 src/egasp 一致。"""

from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from shared.payload import PACKAGE_IGNORE_PATTERNS  # noqa: E402

_SPEC = importlib.util.spec_from_file_location("spreadsheet_candidate", ROOT / "tools/build/spreadsheet_candidate.py")
assert _SPEC.loader is not None
candidate = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(candidate)


def _payload_with_source(tmp_path: Path) -> tuple[Path, Path]:
    payload = tmp_path / "payload"
    bundled = payload / "packages" / "egasp"
    shutil.copytree(
        ROOT / "src" / "egasp",
        bundled,
        ignore=shutil.ignore_patterns(*PACKAGE_IGNORE_PATTERNS),
    )
    return payload, bundled


def test_matching_payload_passes(tmp_path) -> None:
    payload, bundled = _payload_with_source(tmp_path)
    assert not (bundled / "data" / "egw-tp5").exists()
    assert not (bundled / "data" / "egw-sr1").exists()
    assert (bundled / "data" / "_egw_tp5.py").is_file()
    assert (bundled / "data" / "_egw_sr1.py").is_file()
    candidate.validate_bridge_payload(payload)


def test_modified_module_is_rejected(tmp_path) -> None:
    payload, bundled = _payload_with_source(tmp_path)
    bridge = bundled / "spreadsheet_bridge.py"
    bridge.write_text(bridge.read_text(encoding="utf-8") + "\n# stale\n", encoding="utf-8")
    with pytest.raises(ValueError, match="不一致"):
        candidate.validate_bridge_payload(payload)


def test_missing_module_is_rejected(tmp_path) -> None:
    payload, bundled = _payload_with_source(tmp_path)
    (bundled / "kernel.py").unlink()
    with pytest.raises(ValueError, match="缺失"):
        candidate.validate_bridge_payload(payload)


def test_extra_module_is_rejected(tmp_path) -> None:
    payload, bundled = _payload_with_source(tmp_path)
    (bundled / "stale_module.py").write_text("x = 1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="多余"):
        candidate.validate_bridge_payload(payload)


def test_missing_package_dir_is_rejected(tmp_path) -> None:
    with pytest.raises(ValueError, match="缺少 packages/egasp"):
        candidate.validate_bridge_payload(tmp_path)
