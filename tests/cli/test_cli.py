"""CLI 入口与输入校验的自动化用例。

覆盖：参数解析默认值 / 非法 choices、非交互查询的成功与错误退出码、
C/K 单位一致性、有效域与非法类型异常。
"""

from __future__ import annotations

import json

import pytest

from egasp import EGASP, InvalidInputError, PropertyOutOfRangeError
from egasp.__main__ import build_parser, main

# ---------------------------------------------------------------------------
# 参数解析
# ---------------------------------------------------------------------------


def test_parse_defaults() -> None:
    args = build_parser().parse_args(["25"])
    assert args.query_temp == [25.0]
    assert args.query_type == "volume"
    assert args.query_value == 0.5
    assert args.unit == "C"
    assert args.format == "table"


def test_parse_aliases_and_kelvin() -> None:
    args = build_parser().parse_args(["-qt", "m", "-qv", "0.3", "-u", "K", "10"])
    assert args.query_type == "m"
    assert args.query_value == 0.3
    assert args.unit == "K"


def test_invalid_query_type_choice() -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args(["-qt", "foo", "25"])


def test_invalid_concentration_range() -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args(["-qv", "1.2", "25"])


# ---------------------------------------------------------------------------
# 非交互 CLI 退出码
# ---------------------------------------------------------------------------


def test_cli_single_table() -> None:
    rc = main(["25"])
    assert rc == 0


def test_cli_json_output() -> None:
    rc = main(["--format", "json", "25"])
    assert rc == 0


def test_cli_multi_temp() -> None:
    rc = main(["10", "20", "30"])
    assert rc == 0


def test_cli_out_of_range_temp() -> None:
    rc = main(["200"])
    assert rc == 1


def test_cli_missing_temp() -> None:
    rc = main(["--verbose"])
    assert rc == 1


# ---------------------------------------------------------------------------
# 内核行为与单位一致性
# ---------------------------------------------------------------------------


def test_props_c_kelvin_consistency() -> None:
    eg = EGASP()
    c = eg.props(25.0, "volume", 0.5)
    k = eg.props(298.15, "volume", 0.5, temp_unit="K")
    # 密度/比热容等物性不随单位变化
    assert abs(c[4] - k[4]) < 1e-9  # rho
    assert abs(c[5] - k[5]) < 1e-9  # cp
    # 冰点/沸点在 K 模式下应相差 273.15
    assert abs((k[2] - c[2]) - 273.15) < 1e-9
    assert abs((k[3] - c[3]) - 273.15) < 1e-9


def test_props_out_of_range_raises() -> None:
    eg = EGASP()
    with pytest.raises(PropertyOutOfRangeError):
        eg.props(200.0, "volume", 0.5)
    with pytest.raises(PropertyOutOfRangeError):
        eg.props(25.0, "volume", 0.02)


def test_props_invalid_type_raises() -> None:
    eg = EGASP()
    with pytest.raises(InvalidInputError):
        eg.props(25.0, "foo", 0.5)


# ---------------------------------------------------------------------------
# A3 / D2: JSON 浓度单位标注与质量浓度换算判界
# ---------------------------------------------------------------------------


def test_cli_json_concentration_unit_fraction(capsys: pytest.CaptureFixture[str]) -> None:
    main(["--format", "json", "25"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["units"]["mass"] == "fraction"
    assert payload["units"]["volume"] == "fraction"


def test_cli_mass_in_domain() -> None:
    # 质量 0.902 → 体积 0.89912，在五物性体积域内
    assert main(["-qt", "m", "-qv", "0.902", "25"]) == 0


def test_cli_mass_out_of_domain() -> None:
    # 质量 0.10 → 体积 0.089，超出体积域下界，非交互退出码 1
    assert main(["-qt", "m", "-qv", "0.10", "25"]) == 1
