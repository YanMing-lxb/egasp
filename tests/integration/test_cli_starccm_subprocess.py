"""真实子进程端到端：``python -m egasp starccm`` / ``ccm`` 与 CSV 输出。"""

from __future__ import annotations

import csv


def test_subprocess_export_starccm(run_cli, tmp_path) -> None:
    result = run_cli(tmp_path, "starccm", "0.5", "-o", "egw50.csv")
    assert result.returncode == 0, result.stderr
    assert "已导出 STAR-CCM+ Table(T) 物性表" in result.stdout
    assert "STAR-CCM+ 设置" in result.stdout
    assert result.stderr == ""
    output = tmp_path / "egw50.csv"
    assert output.exists()
    with output.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == ["T_K", "rho", "cp", "k", "mu"]
    assert len(rows) > 400
    temperatures = [float(row[0]) for row in rows[1:]]
    assert temperatures[0] == 235.659
    assert temperatures[-1] == 380.78599999999994
    assert temperatures == sorted(temperatures)


def test_subprocess_ccm_alias_uses_default_fraction_and_filename(run_cli, tmp_path) -> None:
    result = run_cli(tmp_path, "ccm")
    assert result.returncode == 0, result.stderr
    assert "STAR-CCM+ 设置" in result.stdout
    assert result.stderr == ""
    output = tmp_path / "egw50.csv"
    assert output.exists()
    with output.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == ["T_K", "rho", "cp", "k", "mu"]
    assert len(rows) > 400
