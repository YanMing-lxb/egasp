"""工具脚本命令执行失败时必须返回 False，而不是抛 traceback。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location("shared_utils", ROOT / "tools" / "shared" / "utils.py")
assert _SPEC.loader is not None
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)
run_command = _MODULE.run_command


def test_missing_command_returns_false(capsys) -> None:
    assert run_command(["egasp-command-that-does-not-exist"], "成功", "失败") is False
    captured = capsys.readouterr()
    combined = captured.out + captured.err
    assert "失败" in combined
    assert "Traceback" not in combined
    assert "FileNotFoundError" not in combined
