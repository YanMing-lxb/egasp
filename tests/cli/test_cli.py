"""CLI 入口与输入校验的自动化用例。

覆盖：参数解析默认值 / 非法 choices、非交互查询的成功与错误退出码、
C/K 单位一致性、有效域与非法类型异常。
"""

from __future__ import annotations

import io
import json
import unicodedata

import pytest
from rich.console import Console

import egasp.__main__ as cli
from egasp import InvalidInputError, Mixture, PropertyOutOfRangeError
from egasp.__main__ import build_parser, main
from egasp._abi_contract import PROPERTY_BY_CODE
from egasp._properties import PROPERTY_NAMES, PROPERTY_UNITS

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


def test_cli_single_table_keeps_property_precision(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["25"]) == 0
    out = capsys.readouterr().out
    assert "0.3846" in out
    assert "0.5273" in out


def test_cli_property_labels_and_formats_come_from_contract() -> None:
    assert not hasattr(cli, "_CLI_PROPERTY_LABELS")
    assert not hasattr(cli, "_CLI_PROPERTY_FORMATS")
    assert dict(cli._MULTI_COLS) == {prop: PROPERTY_BY_CODE[prop].cli_format for prop in PROPERTY_NAMES}
    for prop in PROPERTY_NAMES:
        spec = PROPERTY_BY_CODE[prop]
        assert cli._DISPLAY[prop][0] == spec.zh
        assert cli._SINGLE_FORMATS[prop] == spec.cli_format
        assert spec.cli_format


def test_cli_units_follow_property_units_and_temperature_unit() -> None:
    units_c = cli._result_units("C")
    units_k = cli._result_units("K")
    for prop in PROPERTY_NAMES:
        assert cli._DISPLAY[prop][1] == PROPERTY_UNITS[prop]
        assert (units_c[prop], units_k[prop]) == (PROPERTY_UNITS[prop], PROPERTY_UNITS[prop])
    for key in ("valid_min", "valid_max", "freezing_point", "boiling_point"):
        assert cli._DISPLAY[key][1] == ""
        assert (units_c[key], units_k[key]) == ("°C", "K")


def test_cli_single_table_note_clarifies_nonzero_reference(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["25"]) == 0
    out = capsys.readouterr().out.replace("\n", "").replace(" ", "")
    assert "h0/s0" in out
    assert "不为0" in out


def test_cli_multi_temp() -> None:
    rc = main(["10", "20", "30"])
    assert rc == 0


def test_cli_multi_temp_table_not_truncated_at_80_columns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    buffer = io.StringIO()
    console = Console(file=buffer, width=80, color_system=None, force_terminal=False)
    monkeypatch.setattr(cli, "console", console)
    assert main(["10", "20", "25"]) == 0
    out = buffer.getvalue()
    assert "…" not in out
    mix = Mixture(0.5, fraction_type="volume")
    for temp in (10.0, 20.0, 25.0):
        values = mix.properties(temp)
        result = {prop: value for (prop, _spec), value in zip(cli._MULTI_COLS, values, strict=True)}
        for prop, spec in cli._MULTI_COLS:
            assert f"{result[prop]:{spec}}" in out, (temp, prop)


def test_cli_dataset_option_is_not_exposed(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["-d", "sr1", "25"])
    assert exc.value.code == 2

    with pytest.raises(SystemExit):
        build_parser().parse_args(["--help"])
    out = capsys.readouterr().out.lower()
    assert "sr1" not in out
    assert "--dataset" not in out


def test_cli_out_of_range_temp() -> None:
    rc = main(["200"])
    assert rc == 1


def test_cli_error_output_goes_to_stderr(capsys: pytest.CaptureFixture[str]) -> None:
    rc = main(["--format", "json", "200"])
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    error = json.loads(captured.err)
    assert error["error"]["code"] == "out_of_range"
    assert "200" in error["error"]["message"]


def test_cli_boundary_temp_is_not_rounded() -> None:
    assert main(["125.0000004"]) == 1
    assert main(["-u", "K", "398.1500004"]) == 1
    assert main(["-qv", "0", "125.0000004"]) == 1


def test_cli_kelvin_range_error_keeps_input_unit(capsys: pytest.CaptureFixture[str]) -> None:
    """-u K 越界报错保留输入单位与原始数值，不再回显换算成 °C 的浮点尾数。"""
    rc = main(["--format", "json", "-u", "K", "25"])
    captured = capsys.readouterr()
    assert rc == 1
    error = json.loads(captured.err)["error"]
    assert error["code"] == "out_of_range"
    assert "温度(K)" in error["message"]
    assert "25.0" in error["message"]
    assert "248.14" not in error["message"]
    assert "223.15" in error["message"] and "398.15" in error["message"]


def test_cli_kelvin_endpoint_temperatures_are_accepted() -> None:
    assert main(["--format", "json", "-u", "K", "223.15"]) == 0
    assert main(["--format", "json", "-u", "K", "398.15"]) == 0


def test_cli_omitted_temp_defaults_to_25c_like_excel(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--format", "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["query"]["temperature"] == 25.0
    assert payload["results"][0]["rho"] == 1064.7333959645473

    assert main(["--format", "json", "-u", "K"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["query"]["temperature"] == 298.15
    assert payload["results"][0]["rho"] == 1064.7333959645473


def test_cli_internal_error_uses_exit_code_3(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def boom(*args, **kwargs):
        raise RuntimeError("unexpected")

    monkeypatch.setattr("egasp.__main__.Mixture", boom)
    assert main(["--format", "json", "25"]) == 3
    captured = capsys.readouterr()
    assert captured.out == ""
    assert json.loads(captured.err)["error"]["code"] == "internal_error"


def test_cli_interactive_mode_rejects_non_tty(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("egasp.__main__.sys.stdin.isatty", lambda: False)
    assert main([]) == 1


def test_cli_json_usage_error_is_structured(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--format", "json", "-qt", "m", "-qv", "1.01", "25"])
    assert exc.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    error = json.loads(captured.err)["error"]
    assert error["code"] == "usage_error"
    assert error["message"]


# ---------------------------------------------------------------------------
# 内核行为与单位一致性
# ---------------------------------------------------------------------------


def test_props_c_kelvin_consistency() -> None:
    c = Mixture(0.5, temperature_unit="C").state(T=25.0)
    k = Mixture(0.5, temperature_unit="K").state(T=298.15)
    # 密度/比热容等物性不随单位变化
    assert abs(c.rho - k.rho) < 1e-9
    assert abs(c.cp - k.cp) < 1e-9
    # 有效域上下界在 K 模式下应相差 273.15
    assert abs((k.valid_min - c.valid_min) - 273.15) < 1e-9
    assert abs((k.valid_max - c.valid_max) - 273.15) < 1e-9


def test_props_out_of_range_raises() -> None:
    mix = Mixture(0.5)
    with pytest.raises(PropertyOutOfRangeError):
        mix.property("rho", 200.0)
    with pytest.raises(PropertyOutOfRangeError):
        Mixture(1.02, fraction_type="volume")


def test_props_invalid_type_raises() -> None:
    mix = Mixture(0.5)
    with pytest.raises(InvalidInputError):
        mix.property("foo", 25.0)


# ---------------------------------------------------------------------------
# A3 / D2: JSON 浓度单位标注与质量浓度换算判界
# ---------------------------------------------------------------------------


def test_cli_json_concentration_unit_fraction(capsys: pytest.CaptureFixture[str]) -> None:
    main(["--format", "json", "25"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["units"]["mass"] == "fraction"
    assert payload["units"]["volume"] == "fraction"


def test_cli_json_nan_is_null(capsys: pytest.CaptureFixture[str]) -> None:
    # 纯水 101 °C 是相态无效格：JSON 必须输出 null，而不是让 NaN 崩掉编码器。
    rc = main(["-qv", "0", "--format", "json", "101"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["results"][0]["rho"] is None


def test_cli_json_preserves_small_magnitude_precision(capsys: pytest.CaptureFixture[str]) -> None:
    # 纯水 95 °C 的动力黏度约为 3.3644e-4 Pa·s，不能因固定 6 位小数截断为 0.000336。
    rc = main(["-qv", "0", "--format", "json", "95"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    mu = payload["results"][0]["mu"]
    assert mu == pytest.approx(0.0003364399577345409, rel=1e-9)
    assert mu != 0.000336


def test_cli_table_nan_is_na(capsys: pytest.CaptureFixture[str]) -> None:
    # 相态无效格在表格中不能显示 nan；与 JSON 的 null 语义一致。
    assert main(["-qv", "0", "101"]) == 0
    out = capsys.readouterr().out.lower()
    assert "nan" not in out
    assert "n/a" in out


def test_cli_interactive_nonfinite_reprompts(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from egasp.__main__ import _ask_concentration, _ask_temperature

    answers = iter(["nan", "0.5"])
    monkeypatch.setattr("egasp.__main__.Prompt.ask", lambda *args, **kwargs: next(answers))
    assert _ask_concentration() == 0.5

    answers = iter(["nan", "25"])
    monkeypatch.setattr("egasp.__main__.Prompt.ask", lambda *args, **kwargs: next(answers))
    assert _ask_temperature("C") == 25.0
    assert "程序运行出错" not in capsys.readouterr().out


def test_cli_mass_in_domain() -> None:
    # 质量 0.902 → 体积约 0.892，落在 0–1
    assert main(["-qt", "m", "-qv", "0.902", "25"]) == 0


def test_cli_mass_out_of_domain() -> None:
    # 质量分数必须落在 0–1；越界由参数解析直接拒绝（exit 2）
    with pytest.raises(SystemExit) as exc:
        main(["-qt", "m", "-qv", "1.01", "25"])
    assert exc.value.code == 2


def test_cli_json_volume_to_mass_conversion_consistent(capsys: pytest.CaptureFixture[str]) -> None:
    """体积入口：记录中 volume 为输入口径，mass 为换算口径（行为冻结）。"""
    main(["--format", "json", "-qt", "v", "-qv", "0.5", "25"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["query"]["concentration_type"] == "volume"
    rec = payload["results"][0]
    assert rec["volume"] == pytest.approx(0.5)
    assert rec["mass"] == pytest.approx(0.5272704841435676, abs=1e-9)


def test_cli_json_mass_to_volume_conversion_consistent(capsys: pytest.CaptureFixture[str]) -> None:
    """质量入口：记录中 mass 为输入口径，volume 为换算口径（行为冻结）。"""
    main(["--format", "json", "-qt", "m", "-qv", "0.5272704841435676", "25"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["query"]["concentration_type"] == "mass"
    rec = payload["results"][0]
    assert rec["mass"] == pytest.approx(0.5272704841435676, abs=1e-9)
    assert rec["volume"] == pytest.approx(0.5, abs=1e-9)


# ---------------------------------------------------------------------------
# CLI 输出排版（74 列版心 / 中文帮助 / 表单样式）
# ---------------------------------------------------------------------------


def _display_width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(char) in {"W", "F"} else 1 for char in text)


def test_cli_single_table_layout_and_no_fraction_word(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["25"]) == 0
    out = capsys.readouterr().out
    assert "fraction" not in out
    assert "质量浓度" in out and "体积浓度" in out
    assert "密度 kg/m³" in out and "比热容 J/(kg·K)" in out
    assert "egasp · 乙二醇水溶液物性查询" in out
    assert max(_display_width(line) for line in out.splitlines()) <= 74


def test_cli_multi_table_layout_fits_74_columns(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["10", "50", "90"]) == 0
    out = capsys.readouterr().out
    assert "…" not in out
    assert "换算浓度" in out and "质量浓度 52.73 %" in out
    assert max(_display_width(line) for line in out.splitlines()) <= 74


def test_cli_help_layout_is_chinese_and_fits_74_columns(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        build_parser().parse_args(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "用法:" in out
    assert "输入参数:" in out and "输出选项:" in out and "其他:" in out
    assert "Options:" not in out
    assert max(_display_width(line) for line in out.splitlines()) <= 74


def test_cli_error_message_is_aligned_to_layout(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["200"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "[✕] 错误:" in captured.err
    assert "提示:" in captured.err
    assert max(_display_width(line) for line in captured.err.splitlines()) <= 74
