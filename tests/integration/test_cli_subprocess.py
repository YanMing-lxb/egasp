"""真实子进程端到端冒烟：经 ``run_cli`` 启动 ``python -m egasp`` 校验退出码与输出。

与 ``tests/cli`` 的进程内调用互补：这里走完整的解释器启动、模块解析与
入口分派链路，捕获打包/入口点层面才会暴露的问题。
"""

from __future__ import annotations

import re


def test_subprocess_version(run_cli, tmp_path) -> None:
    result = run_cli(tmp_path, "--version")
    assert result.returncode == 0, result.stderr
    assert re.search(r"egasp\s+\d+\.\d+\.\d+", result.stdout)


def test_subprocess_json_query(run_cli, tmp_path) -> None:
    result = run_cli(tmp_path, "--format", "json", "25")
    assert result.returncode == 0, result.stderr
    assert '"rho"' in result.stdout
