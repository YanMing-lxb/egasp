"""公共 API 精度回归：全网格标量/数组一致、反解精度与 Newton 端点残差。"""

from __future__ import annotations

import numpy as np
import pytest

from egasp import PROPERTY_NAMES, Mixture

CASES = {
    "tp5": (0.0, 0.0445, 0.25, 0.5, 0.75, 0.9, 1.0),
    "sr1": (0.1, 0.3, 0.5, 0.7, 0.9),
}


def test_six_properties_scalar_array_agree_on_full_grid() -> None:
    max_domain_rel = {name: 0.0 for name in PROPERTY_NAMES}
    for dataset, volumes in CASES.items():
        for volume in volumes:
            mix = Mixture(volume, dataset=dataset)
            lo, hi = mix.valid_range
            grid = np.linspace(lo + 1e-6, hi - 1e-6, 241)
            rows = mix.properties(grid)
            for index, name in enumerate(PROPERTY_NAMES):
                scalar_rows = np.array([mix.property(name, float(temp)) for temp in grid])
                diff = np.abs(scalar_rows - rows[index])
                scale = max(1.0, float(np.max(np.abs(rows[index]))))
                max_domain_rel[name] = max(max_domain_rel[name], float(diff.max() / scale))
    assert max(max_domain_rel.values()) <= 1e-12


def test_inversion_precision_and_newton_residuals() -> None:
    for dataset, volumes in CASES.items():
        for volume in volumes:
            mix = Mixture(volume, dataset=dataset)
            lo, hi = mix.valid_range
            grid = np.linspace(lo + 0.05, hi - 0.05, 97)
            rows = mix.properties(grid)
            for coord in ("h", "s"):
                values = rows[PROPERTY_NAMES.index(coord)]
                solved = mix.temperature(**{coord: values})
                assert np.max(np.abs(solved - grid)) <= 1e-9
                back = mix.property(coord, solved)
                cp = mix.property("cp", solved)
                assert np.max(np.abs(back - values) / cp) <= 1e-11
                # 标量路径与数组路径命中同一权威曲面
                scalar_t = mix.temperature(**{coord: float(values[23])})
                assert scalar_t == pytest.approx(float(grid[23]), abs=1e-9)


def test_inversion_anchor_table_and_warmup_are_consistent() -> None:
    mix = Mixture(0.5, dataset="sr1")
    h_value = mix.property("h", 31.25)
    first = mix.temperature(h=h_value)
    second = mix.temperature(h=h_value)
    assert first == pytest.approx(31.25, abs=1e-9)
    assert second == pytest.approx(31.25, abs=1e-9)
    # 数组与标量共享惰性锚点；锚点表是内部实现，但必须以同一 h(T) 曲面为准
    array_t = mix.temperature(h=np.array([h_value, mix.property("h", 60.0)]))
    assert array_t.shape == (2,)
    assert array_t[0] == pytest.approx(31.25, abs=1e-9)
    assert array_t[1] == pytest.approx(60.0, abs=1e-9)
