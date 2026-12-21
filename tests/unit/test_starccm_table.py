"""STAR-CCM+ ``Table(T)`` 导出模块的单元测试：网格、CSV 契约与默认文件名。"""

from __future__ import annotations

import math

import pytest

from egasp import Mixture
from egasp._starccm import (
    STARCCM_COLUMNS,
    STARCCM_MAX_STEP_K,
    build_temperature_grid,
    default_starccm_filename,
    read_starccm_table,
    write_starccm_table,
)
from egasp.exceptions import InvalidInputError


def test_build_temperature_grid_is_uniform_with_exact_endpoints() -> None:
    lo, hi = 235.0, 380.0
    temperatures, step = build_temperature_grid((lo, hi))
    assert step <= STARCCM_MAX_STEP_K
    assert temperatures[0] == lo
    assert temperatures[-1] == hi
    assert len(temperatures) == math.ceil((hi - lo) / STARCCM_MAX_STEP_K) + 1
    diffs = [right - left for left, right in zip(temperatures[:-1], temperatures[1:], strict=True)]
    assert max(diffs) - min(diffs) <= 1e-9
    assert all(step - 1e-12 <= diff <= step + 1e-12 for diff in diffs)


@pytest.mark.parametrize(
    ("valid_range", "step"),
    [((10.0, 10.0), 0.25), ((20.0, 10.0), 0.25), ((0.0, 300.0), 0.0), ((0.0, 300.0), -0.25)],
)
def test_build_temperature_grid_rejects_invalid_inputs(valid_range: tuple[float, float], step: float) -> None:
    with pytest.raises(InvalidInputError):
        build_temperature_grid(valid_range, max_step_k=step)


def test_default_starccm_filename() -> None:
    assert default_starccm_filename(0.5) == "egasp-starccm-vf50.csv"
    assert default_starccm_filename(0.4) == "egasp-starccm-vf40.csv"
    assert default_starccm_filename(0.125) == "egasp-starccm-vf12.5.csv"


def test_write_table_csv_contract(tmp_path) -> None:
    output = tmp_path / "egw50.csv"
    info = write_starccm_table(0.5, output)
    assert output.exists()
    header, rows = read_starccm_table(output)
    assert header == STARCCM_COLUMNS == ("T_K", "rho", "cp", "k", "mu")
    assert len(rows) == info.row_count
    assert info.columns == header
    assert info.volume_fraction == pytest.approx(0.5)
    assert info.mass_fraction == pytest.approx(0.5272704841435676, abs=1e-12)
    assert info.step_k <= STARCCM_MAX_STEP_K

    mix = Mixture(0.5, temperature_unit="K")
    temperatures = [float(row[0]) for row in rows]
    assert temperatures[0] == pytest.approx(mix.valid_range[0], abs=1e-12)
    assert temperatures[-1] == pytest.approx(mix.valid_range[1], abs=1e-12)
    assert info.temperature_min_k == temperatures[0]
    assert info.temperature_max_k == temperatures[-1]
    assert all(right > left for left, right in zip(temperatures[:-1], temperatures[1:], strict=True))
    diffs = [right - left for left, right in zip(temperatures[:-1], temperatures[1:], strict=True)]
    assert max(diffs) - min(diffs) <= 1e-9

    for row_index in (0, 1, len(rows) // 2, len(rows) - 1):
        row = rows[row_index]
        assert len(row) == 5
        temperature = float(row[0])
        for column_index, name in enumerate(("rho", "cp", "k", "mu"), start=1):
            value = float(row[column_index])
            assert math.isfinite(value) and value > 0
            assert value == pytest.approx(mix.property(name, temperature), rel=1e-15, abs=0.0)


@pytest.mark.parametrize("volume_fraction", [0.0, 0.3, 1.0])
def test_write_table_covers_valid_range_for_boundary_concentrations(tmp_path, volume_fraction) -> None:
    output = tmp_path / f"egw_{volume_fraction}.csv"
    info = write_starccm_table(volume_fraction, output)
    header, rows = read_starccm_table(output)
    assert header == STARCCM_COLUMNS
    mix = Mixture(volume_fraction, temperature_unit="K")
    assert info.temperature_min_k == pytest.approx(mix.valid_range[0], abs=1e-12)
    assert info.temperature_max_k == pytest.approx(mix.valid_range[1], abs=1e-12)
    assert info.row_count == len(rows) > 400
    assert all(len(row) == 5 for row in rows)
    for row in (rows[0], rows[-1]):
        values = [float(cell) for cell in row]
        assert all(math.isfinite(value) and value > 0 for value in values)


def test_write_table_unwritable_path_raises_invalid_input(tmp_path) -> None:
    missing_parent = tmp_path / "missing" / "egw50.csv"
    with pytest.raises(InvalidInputError, match="无法写入输出文件"):
        write_starccm_table(0.5, missing_parent)
