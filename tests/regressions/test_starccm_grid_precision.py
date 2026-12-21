"""STAR-CCM+ 导出网格的三次插值精度回归门禁。

用局部三次 Hermite（Catmull-Rom，中心差分斜率）代理求解器的 Cubic Interpolation，
检查 0.25 K 均匀网格相对 egasp 直接求值的最大相对偏差。
"""

from __future__ import annotations

import numpy as np
import pytest

from egasp import Mixture
from egasp._starccm import STARCCM_MAX_STEP_K, read_starccm_table, write_starccm_table


def _cubic_hermite(x: np.ndarray, y: np.ndarray, xq: np.ndarray) -> np.ndarray:
    """等距/非等距节点上的局部三次 Hermite 插值（端点单侧斜率）。"""
    n = len(x)
    slopes = np.empty(n)
    slopes[1:-1] = (y[2:] - y[:-2]) / (x[2:] - x[:-2])
    slopes[0] = (y[1] - y[0]) / (x[1] - x[0])
    slopes[-1] = (y[-1] - y[-2]) / (x[-1] - x[-2])
    index = np.clip(np.searchsorted(x, xq, side="right") - 1, 0, n - 2)
    x0, x1 = x[index], x[index + 1]
    h = x1 - x0
    t = (xq - x0) / h
    y0, y1 = y[index], y[index + 1]
    m0, m1 = slopes[index] * h, slopes[index + 1] * h
    t2, t3 = t * t, t * t * t
    return (2 * t3 - 3 * t2 + 1) * y0 + (t3 - 2 * t2 + t) * m0 + (-2 * t3 + 3 * t2) * y1 + (t3 - t2) * m1


def _sample_fractions() -> np.ndarray:
    return np.array([0.25, 0.5, 0.75])


@pytest.mark.parametrize(
    ("volume_fraction", "mu_limit"),
    [(0.3, 2e-4), (0.5, 2e-4), (0.72, 3e-3)],
)
def test_cubic_interpolation_error_stays_within_gate(tmp_path, volume_fraction: float, mu_limit: float) -> None:
    output = tmp_path / f"egw_{volume_fraction}.csv"
    info = write_starccm_table(volume_fraction, output)
    assert info.step_k <= STARCCM_MAX_STEP_K
    assert info.row_count <= 700

    _header, rows = read_starccm_table(output)
    data = np.array([[float(cell) for cell in row] for row in rows], dtype=np.float64)
    temperatures = data[:, 0]
    properties = {"rho": data[:, 1], "cp": data[:, 2], "k": data[:, 3], "mu": data[:, 4]}

    fractions = _sample_fractions()
    query = (temperatures[:-1, None] + fractions[None, :] * np.diff(temperatures)[:, None]).ravel()
    mix = Mixture(volume_fraction, temperature_unit="K")
    reference = mix.properties(query, names=("rho", "cp", "k", "mu"))
    limits = {"rho": 5e-6, "cp": 5e-6, "k": 5e-6, "mu": mu_limit}
    for row_index, name in enumerate(("rho", "cp", "k", "mu")):
        interpolated = _cubic_hermite(temperatures, properties[name], query)
        relative_error = float(np.max(np.abs(interpolated - reference[row_index]) / np.abs(reference[row_index])))
        assert relative_error < limits[name], (volume_fraction, name, relative_error)
