"""CLI JSON 输出契约回归：成功为纯 JSON，失败只写 stderr。"""

from __future__ import annotations

import json

import pytest

from egasp.__main__ import main


def test_json_success_is_pure_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--format", "json", "25"]) == 0
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["dataset"] == "tp5"
    assert payload["query"]["unit"] == "C"
    record = payload["results"][0]
    assert set(record) == {"mass", "volume", "freezing", "boiling", "rho", "cp", "h", "k", "mu", "s"}
    assert record["s"] == -289.319091100697
    assert payload["units"]["s"] == "J/kg·K"
    assert captured.err == ""


def test_json_failure_writes_nothing_to_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--format", "json", "200"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "错误" in captured.err
