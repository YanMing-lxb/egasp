"""ABI 版本必须由 VBA、Python 与 C 探针三处保持一致。"""

from __future__ import annotations

import re
from pathlib import Path

from egasp.spreadsheet_bridge import ABI_VERSION

ROOT = Path(__file__).resolve().parents[2]


def test_abi_version_is_single_value() -> None:
    vba = (ROOT / "addin" / "EGASP_Native.bas").read_text(encoding="ascii")
    probe = (ROOT / "tools" / "build" / "spreadsheet_probe.c").read_text(encoding="utf-8")

    vba_match = re.search(r"BRIDGE_ABI\s+As\s+Long\s*=\s*(\d+)", vba)
    probe_match = re.search(r"version\(\)\s*!=\s*(\d+)", probe)
    assert vba_match, "VBA BRIDGE_ABI 常量未找到"
    assert probe_match, "C 探针 ABI 常量未找到"
    assert int(vba_match.group(1)) == ABI_VERSION
    assert int(probe_match.group(1)) == ABI_VERSION
