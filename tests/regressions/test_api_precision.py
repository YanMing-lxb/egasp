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


def test_inversion_coordinate_specs_define_derivatives() -> None:
    from egasp._inversion import _COORDS
    from egasp._properties import KELVIN_OFFSET

    cp = 3500.0
    t_c = 25.0
    assert _COORDS["h"].props == ("h", "cp")
    assert _COORDS["s"].props == ("s", "cp")
    assert _COORDS["h"].slope(cp, t_c) == cp
    assert _COORDS["s"].slope(cp, t_c) == cp / (t_c + KELVIN_OFFSET)


def test_scalar_and_array_paths_share_one_anchor_table() -> None:
    # 标量先建表：数组路径直接惰性转换同一张表
    mix = Mixture(0.5, dataset="tp5")
    h25 = float(mix.property("h", 25.0))
    for _ in range(4):
        assert mix.temperature(h=h25) == pytest.approx(25.0, abs=1e-9)
    temps = np.array([10.0, 25.0, 70.0])
    solved = mix.temperature(h=mix.property("h", temps))
    assert solved == pytest.approx(temps, abs=1e-9)
    # 数组先建表：标量路径直接复用同一张表的元组表示
    mix2 = Mixture(0.5, dataset="tp5")
    temps2 = np.array([5.0, 60.0])
    solved2 = mix2.temperature(h=mix2.property("h", temps2))
    assert solved2 == pytest.approx(temps2, abs=1e-9)
    for temp, h_value in zip(temps2, mix2.property("h", temps2), strict=True):
        assert mix2.temperature(h=float(h_value)) == pytest.approx(float(temp), abs=1e-9)
