"""工具脚本命令执行失败时必须返回 False，而不是抛 traceback。"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import time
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


def test_timeout_kills_process_tree_and_returns_false(tmp_path, capsys) -> None:
    pid_file = tmp_path / "grandchild.pid"
    child_code = (
        "import pathlib, subprocess, sys, time\n"
        "grandchild = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
        f"pathlib.Path({str(pid_file)!r}).write_text(str(grandchild.pid), encoding='ascii')\n"
        "time.sleep(30)\n"
    )
    started = time.monotonic()
    result = run_command([sys.executable, "-c", child_code], "成功", "失败", timeout=2, process_name="超时测试")
    elapsed = time.monotonic() - started
    assert result is False
    assert elapsed < 12
    combined = capsys.readouterr().out + capsys.readouterr().err
    assert "超时" in combined or "timed out" in combined
    assert pid_file.is_file()
    grandchild_pid = int(pid_file.read_text(encoding="ascii"))
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and _pid_alive(grandchild_pid):
        time.sleep(0.1)
    assert not _pid_alive(grandchild_pid)


def _pid_alive(pid: int) -> bool:
    if sys.platform == "win32":
        result = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, check=False
        )
        return str(pid) in result.stdout
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True
