"""CLI JSON 输出契约回归：成功为纯 JSON，失败只写 stderr。"""

from __future__ import annotations

import json

import pytest

from egasp.__main__ import main


def test_json_success_is_pure_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--format", "json", "25"]) == 0
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["schema_version"] == 2
    assert payload["dataset"] == "tp5"
    assert payload["query"]["unit"] == "C"
    record = payload["results"][0]
    assert set(record) == {
        "temperature",
        "phase",
        "mass",
        "volume",
        "freezing",
        "boiling",
        "rho",
        "mu",
        "cp",
        "k",
        "h",
        "s",
    }
    assert record["temperature"] == 25.0
    assert record["phase"] == "single_phase"
    # JSON 输出保留 IEEE-754 双精度原值（与库内一致，不再截断到 12 位小数）。
    assert record["s"] == -289.31945874135545
    assert record["rho"] == 1064.7333959645464
    assert record["mu"] == 0.0034544592237238047
    assert payload["units"]["s"] == "J/kg·K"
    assert captured.err == ""


def test_json_failure_writes_nothing_to_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--format", "json", "200"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    error = json.loads(captured.err)["error"]
    assert error["code"] == "out_of_range"
    assert "200" in error["message"]


def test_json_multi_temperature_and_phase_invalid_nulls(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["--format", "json", "-u", "K", "298.15", "393.15"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema_version"] == 2
    assert payload["query"]["unit"] == "K"
    assert payload["query"]["temperature"] == [298.15, 393.15]
    assert len(payload["results"]) == 2
    assert payload["results"][0]["temperature"] == 298.15
    assert payload["results"][0]["phase"] == "single_phase"
    assert payload["results"][0]["rho"] == 1064.7333959645464
    # 393.15 K = 120 °C，超过 50 vol% 沸点 -> 六物性为 null，浓度换算与相界仍保留。
    second = payload["results"][1]
    assert second["temperature"] == 393.15
    assert second["phase"] == "phase_invalid"
    assert second["rho"] is None and second["s"] is None
    assert second["volume"] == 0.5
    assert second["boiling"] == pytest.approx(107.636 + 273.15, abs=1e-9)
    assert payload["units"]["boiling"] == "K"


def test_json_unit_and_units_keys_contract(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--format", "json", "-qt", "mass", "-qv", "0.3", "10"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["query"]["concentration_type"] == "mass"
    assert payload["query"]["temperature"] == 10.0
    assert set(payload["units"]) == {
        "mass",
        "volume",
        "freezing",
        "boiling",
        "rho",
        "cp",
        "h",
        "s",
        "k",
        "mu",
    }
