"""真实子进程端到端冒烟：经 ``run_cli`` 启动 ``python -m egasp`` 校验退出码与输出。

与 ``tests/cli`` 的进程内调用互补：这里走完整的解释器启动、模块解析与
入口分派链路，捕获打包/入口点层面才会暴露的问题。
"""

from __future__ import annotations

import json
import re

import pytest


@pytest.mark.parametrize("option", ["--version", "-v", "-V"])
def test_subprocess_version(run_cli, tmp_path, option) -> None:
    result = run_cli(tmp_path, option)
    assert result.returncode == 0, result.stderr
    assert re.search(r"egasp\s+\d+\.\d+\.\d+", result.stdout)


@pytest.mark.parametrize("temperatures", [("25",), ("25", "30")])
def test_subprocess_json_query(run_cli, tmp_path, temperatures) -> None:
    result = run_cli(tmp_path, "--format", "json", *temperatures)
    assert result.returncode == 0, result.stderr
    assert "DEBUG" not in result.stderr
    payload = json.loads(result.stdout)
    assert len(payload["results"]) == len(temperatures)
    assert payload["results"][0]["rho"] == pytest.approx(1064.7333959645464, rel=1e-12)
    if len(temperatures) > 1:
        assert payload["results"][1]["rho"] < payload["results"][0]["rho"]


@pytest.mark.parametrize("option", ["--verbose", "-vb"])
def test_subprocess_verbose_json_query(run_cli, tmp_path, option) -> None:
    result = run_cli(tmp_path, option, "--format", "json", "25")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["results"][0]["rho"] == pytest.approx(1064.7333959645464, rel=1e-12)
    assert "DEBUG" in result.stderr
    assert "物性查询" in result.stderr


@pytest.mark.parametrize("option", ["--excel", "--single", "--full", "--batch"])
def test_subprocess_rejects_removed_options(run_cli, tmp_path, option) -> None:
    result = run_cli(tmp_path, option)
    assert result.returncode == 2
    assert option in result.stderr
    assert not result.stdout
