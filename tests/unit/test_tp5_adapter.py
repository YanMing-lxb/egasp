"""0.1.15 TP5 适配层：按名取物性、h 零点、纯水与相态。"""

from __future__ import annotations

import numpy as np
import pytest

from egasp.compiled import compile_tp5_mixture
from egasp.data.egw_tp5 import TP5Runtime


def test_metadata_and_names():
    rt = TP5Runtime()
    assert rt.metadata["schema"] == "runtime_table/4"
    assert rt.metadata["version"] == "0.1.15"
    assert rt.metadata["h_reference_c"] == 25.0
    assert rt.property_names == ("rho", "mu", "cp", "k", "h")
    assert rt.property("mu").shape == (21, 176)


def test_mass_volume_roundtrip():
    rt = TP5Runtime()
    assert abs(rt.mass_fraction(50.0) - 0.5272704841435676) < 1e-12
    assert abs(rt.volume_fraction(rt.mass_fraction(50.0)) - 50.0) < 1e-9


def test_h_zero_and_cp_integral():
    rt = TP5Runtime()
    assert abs(rt.h_from_cp(50.0, 0.0)) < 1e-12
    assert 80_000 < rt.h_from_cp(50.0, 25.0) < 90_000
    # 负温焓值为负；以下数值为现表回归锁定基准（非独立物理验证）。
    assert rt.h_from_cp(50.0, -20.0) == pytest.approx(-63562.24048986785, rel=1e-6)
    assert rt.h_from_cp(50.0, -10.0) == pytest.approx(-32158.966076148612, rel=1e-6)
    assert rt.h_from_cp(50.0, -20.0) < 0


def test_pure_water_window():
    rt = TP5Runtime()
    at1 = rt.at(0.0, 1.0)
    at98 = rt.at(0.0, 98.0)
    assert 990 < at1["rho"] < 1000
    assert 1.6e-3 < at1["mu"] < 1.8e-3
    assert 4100 < at1["cp"] < 4250
    assert 0.55 < at1["k"] < 0.59
    assert np.isfinite(list(at98.values())).all()
    assert rt.phase(0.0, 1.0) == "single_phase"
    assert rt.phase(0.0, 98.0) == "single_phase"
    assert rt.phase(0.0, 101.0) == "phase_invalid"


def test_65_70_freezing_and_high_vol_boiling():
    import json

    rt = TP5Runtime()
    phase = json.loads((rt.package / "equation" / "model.json").read_text(encoding="utf-8"))["phase_surface"]
    assert phase["freezing_c"][13] < -40
    assert phase["freezing_c"][14] < -40
    assert phase["boiling_c"][17] > 125
    assert phase["boiling_c"][20] > 190


def test_quality_envelope_and_classes():
    rt = TP5Runtime()
    env = rt.quality_envelope("rho", "limited")
    assert env.shape == (21, 2)
    assert np.isfinite(env[0]).all()
    assert rt.quality(0.0, 1.0, "rho") == "extrapolated"


def test_high_vol_endpoints_are_not_poisoned_by_nan_neighbours():
    """95 vol% 等精确节点不能被相邻 100 vol% 空行乘成 NaN。"""
    rt = TP5Runtime()
    for vol, temp in ((95.0, -15.0), (90.0, -25.0), (85.0, -30.0), (80.0, -40.0)):
        at = rt.at(vol, temp)
        assert np.isfinite(list(at.values())).all(), (vol, temp, at)
        idx = int(np.argmin(np.abs(rt.vol_pct - vol)))
        j = int(np.argmin(np.abs(rt.T_C - temp)))
        k = rt.property_names.index("rho")
        assert at["rho"] == rt._values[idx, k, j]
        assert rt.quality(vol, temp, "rho") != "not_applicable"
        assert rt.phase(vol, temp) == "single_phase"


def test_95_vol_compiled_mixture_matches_adapter():
    rt = TP5Runtime()
    cm = compile_tp5_mixture(95.0)
    values = dict(zip(cm.property_names, cm.evaluate(-15.0), strict=True))
    at = rt.at(95.0, -15.0)
    for name in cm.property_names:
        assert values[name] == at[name]
    assert np.isfinite(list(values.values())).all()


def test_exact_nodes_never_return_nan_when_direct_row_is_valid():
    """扫描全部精确节点：直接行有限而 at() 返回 NaN 的格数必须为 0。"""
    rt = TP5Runtime()
    wrong = 0
    for i, vol in enumerate(rt.vol_pct):
        for j, temp in enumerate(rt.T_C):
            if not np.isfinite(rt._values[i, :, j]).all():
                continue
            if not np.isfinite(list(rt.at(float(vol), float(temp)).values())).all():
                wrong += 1
    assert wrong == 0


def test_temperature_bounds_raise():
    rt = TP5Runtime()
    with pytest.raises(ValueError):
        rt.at(50.0, 130.0)
    with pytest.raises(ValueError):
        rt.at_many(50.0, np.array([25.0, 130.0]))
    with pytest.raises(ValueError):
        rt.h_from_cp(50.0, 130.0)


def test_at_many_masks_phase_invalid_nodes():
    """批量温度中相态无效节点必须置 NaN，有效节点保持有限。"""
    rt = TP5Runtime()
    values = rt.at_many(0.0, np.array([1.0, 101.0]))
    assert np.isfinite(values["rho"][0])
    assert np.isnan(values["rho"][1])
    assert np.isnan(values["h"][1])


def test_h_from_cp_invalid_interval_is_nan():
    """积分区间跨相态无效格时返回 NaN，不给出部分积分焓值。"""
    rt = TP5Runtime()
    assert np.isnan(rt.h_from_cp(0.0, 101.0))
    assert np.isfinite(rt.h_from_cp(0.0, 25.0))
