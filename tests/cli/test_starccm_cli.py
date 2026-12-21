"""``egasp export-starccm`` 子命令的解析、退出码与输出行为测试。"""

from __future__ import annotations

import pytest

from egasp.__main__ import STARCCM_SUBCOMMAND, build_parser, build_starccm_parser, main
from egasp._starccm import read_starccm_table


def test_export_starccm_explicit_output(tmp_path, capsys: pytest.CaptureFixture[str]) -> None:
    output = tmp_path / "egw50.csv"
    rc = main([STARCCM_SUBCOMMAND, "0.5", "-o", str(output)])
    assert rc == 0
    captured = capsys.readouterr()
    assert "已导出" in captured.out
    assert str(output) in captured.out
    assert captured.err == ""
    header, rows = read_starccm_table(output)
    assert header == ("T_K", "rho", "cp", "k", "mu")
    assert len(rows) > 400


def test_export_starccm_default_filename_in_current_directory(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    assert main([STARCCM_SUBCOMMAND, "0.4"]) == 0
    output = tmp_path / "egasp-starccm-vf40.csv"
    assert output.exists()
    assert "egasp-starccm-vf40.csv" in capsys.readouterr().out
    header, rows = read_starccm_table(output)
    assert header == ("T_K", "rho", "cp", "k", "mu")
    assert rows


@pytest.mark.parametrize("bad_fraction", ["1.2", "-0.1", "abc"])
def test_export_starccm_rejects_bad_fraction(bad_fraction: str) -> None:
    with pytest.raises(SystemExit) as exc:
        main([STARCCM_SUBCOMMAND, bad_fraction, "-o", "unused.csv"])
    assert exc.value.code == 2


def test_export_starccm_write_error_returns_user_error(tmp_path, capsys: pytest.CaptureFixture[str]) -> None:
    output = tmp_path / "missing" / "egw50.csv"
    rc = main([STARCCM_SUBCOMMAND, "0.5", "-o", str(output)])
    assert rc == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "无法写入输出文件" in captured.err


def test_export_starccm_help_and_root_help_mention_subcommand(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        build_starccm_parser().parse_args(["--help"])
    assert exc.value.code == 0
    help_text = capsys.readouterr().out
    assert "VOLUME_FRACTION" in help_text
    assert "Table(T)" in help_text
    assert "Cubic Interpolation" in help_text

    with pytest.raises(SystemExit) as exc:
        build_parser().parse_args(["--help"])
    assert exc.value.code == 0
    root_help = capsys.readouterr().out
    assert STARCCM_SUBCOMMAND in root_help


def test_export_starccm_verbose_flag_succeeds(tmp_path) -> None:
    output = tmp_path / "egw30.csv"
    assert main([STARCCM_SUBCOMMAND, "0.3", "-o", str(output), "-vb"]) == 0
    assert output.exists()
