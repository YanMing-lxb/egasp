"""真实子进程端到端冒烟：经 ``run_cli`` 启动 ``python -m egasp`` 校验退出码与输出。

与 ``tests/cli`` 的进程内调用互补：这里走完整的解释器启动、模块解析与
入口分派链路，捕获打包/入口点层面才会暴露的问题。
"""

from __future__ import annotations

import json
import re

import pytest


def test_subprocess_version(run_cli, tmp_path) -> None:
    result = run_cli(tmp_path, "--version")
    assert result.returncode == 0, result.stderr
    assert re.search(r"egasp\s+\d+\.\d+\.\d+", result.stdout)


@pytest.mark.parametrize("temperatures", [("25",), ("25", "30")])
def test_subprocess_json_query(run_cli, tmp_path, temperatures) -> None:
    result = run_cli(tmp_path, "--format", "json", *temperatures)
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    if len(temperatures) == 1:
        assert payload["results"]["rho"] == 1071.11
    else:
        assert len(payload["results"]) == 2
        assert payload["results"][0]["rho"] == 1071.11
        assert payload["results"][1]["rho"] < 1071.11


def test_excel_invalid_single_request(run_cli, tmp_path) -> None:
    result = run_cli(tmp_path, "--excel", "--single", "--temp=999", "--quiet")
    assert result.returncode == 0, result.stderr
    assert len(result.stdout.splitlines()) == 1
    assert result.stdout.startswith("#ERROR:")
    assert not result.stderr


def test_excel_batch_retains_valid_rows_after_an_error(run_cli, tmp_path) -> None:
    source = tmp_path / "requests.json"
    source.write_text(
        json.dumps([{"prop": "unknown"}, {"temp": "bad"}, [], {"temp": 25}, {"value": True}, {"temp": "30"}]),
        encoding="utf-8",
    )
    result = run_cli(tmp_path, "--excel", "--batch", "--input", str(source))
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert (report["success_count"], report["error_count"]) == (2, 4)
    assert report["results"][0]["error"]["code"] == 1005
    assert report["results"][1]["error"]["code"] == 1001
    assert report["results"][2]["error"]["code"] == 1001
    assert report["results"][3]["density"]["value"] == 1071.11
    assert report["results"][4]["error"]["code"] == 1001
    assert report["results"][5]["density"]["value"] < 1071.11


@pytest.mark.parametrize("contents", ['[{"temp":', '{"temp":25}'])
def test_excel_invalid_batch_document(run_cli, tmp_path, contents) -> None:
    source = tmp_path / "invalid.json"
    source.write_text(contents, encoding="utf-8")
    result = run_cli(tmp_path, "--excel", "--batch", "--input", str(source))
    assert result.returncode == 1
    assert "批量请求" in result.stderr
    assert "Traceback" not in result.stderr
    assert not result.stdout
