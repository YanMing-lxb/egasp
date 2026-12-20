"""EGW-TP5 内嵌系数模型适配层：按名取物性、h/s 参考点、纯水与相态。"""

from __future__ import annotations

import numpy as np
import pytest

from egasp.compiled import compile_tp5_mixture
from egasp.data import _egw_tp5
from egasp.data.runtime_adapter import TP5Runtime


def test_metadata_and_names():
    rt = TP5Runtime()
    assert rt.metadata["version"] == "0.1.16"
    assert rt.metadata["dataset"]["id"] == "egw.tp5"
    assert rt.metadata["h_reference_c"] == 25.0
    assert rt.property_names == ("rho", "mu", "cp", "k", "h", "s")
    assert len(rt.vol_pct) == 114
    assert len(rt.freezing_c) == len(rt.vol_pct)
    assert rt.at(0.5, 25.0)["s"] == pytest.approx(-289.31945874135545)
    assert rt.at(0.5, 25.0)["h"] == pytest.approx(-187512.95765073207)


def test_25c_is_integral_origin_not_zero_baseline():
    """25 °C 是显热积分起点，不是 h/s 零点；h0/s0 随浓度变化且非零。"""
    rt = TP5Runtime()
    at25 = rt.at(0.5, 25.0)
    assert at25["h"] != 0.0 and at25["s"] != 0.0
    assert at25["h"] == pytest.approx(-187512.95765073207)
    assert at25["s"] == pytest.approx(-289.31945874135545)
    w = rt.mass_fraction(0.5)
    assert _egw_tp5.evaluate("dh", w, 25.0) == 0.0
    assert _egw_tp5.evaluate("ds", w, 25.0) == 0.0
    # 同浓度温差得到的显热/熵变与 dh/ds 一致。
    at80 = rt.at(0.5, 80.0)
    assert at80["h"] - at25["h"] == pytest.approx(_egw_tp5.evaluate("dh", w, 80.0), rel=1e-6, abs=1e-6)
    assert at80["s"] - at25["s"] == pytest.approx(_egw_tp5.evaluate("ds", w, 80.0), rel=1e-6, abs=1e-9)


def test_mass_volume_roundtrip():
    rt = TP5Runtime()
    assert abs(rt.mass_fraction(0.5) - 0.5272704841435676) < 1e-12
    assert abs(rt.volume_fraction(rt.mass_fraction(0.5)) - 0.5) < 1e-9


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
    rt = TP5Runtime()
    # 114 节点相界曲面中 65/70 vol% 的冻结温度低于 -40 °C，高浓度沸点 >125 / >190 °C。
    for vol, freeze_lo, boil_lo in ((65.0, -40.0, 0.0), (70.0, -40.0, 0.0), (85.0, 0.0, 125.0), (100.0, 0.0, 190.0)):
        freezing, boiling = rt.phase_limits(vol / 100.0)
        assert freezing < freeze_lo, (vol, freezing)
        if boil_lo:
            assert boiling > boil_lo, (vol, boiling)


def test_adapter_agrees_with_embedded_evaluator():
    rt = TP5Runtime()
    model = _egw_tp5._load_embedded()  # noqa: SLF001 - 同包内嵌模型
    for vol, temp in ((0.1, 25.0), (0.5, 25.0), (0.9, 80.0)):
        w = rt.mass_fraction(vol)
        at = rt.at(vol, temp)
        for name in rt.property_names:
            expected = _egw_tp5.evaluate(name, w, temp)
            assert at[name] == pytest.approx(expected, rel=1e-13, abs=1e-13)
    assert model["h_reference_c"] == 25.0
    surface = model["phase_surface"]
    idx50 = surface["vol_pct"].index(50.0)
    assert surface["vol_pct"][0] == 0.0 and surface["vol_pct"][-1] == 100.0
    assert len(surface["vol_pct"]) > 21
    assert surface["boiling_c"][idx50] == pytest.approx(107.636)
    assert surface["freezing_c"][idx50] == pytest.approx(-37.491)


def test_high_vol_endpoints_are_not_poisoned_by_nan_neighbours():
    """高浓度端点在连续模型下保持有限物性。"""
    rt = TP5Runtime()
    for vol, temp in ((0.95, -15.0), (0.90, -25.0), (0.85, -30.0), (0.80, -40.0)):
        at = rt.at(vol, temp)
        assert np.isfinite(list(at.values())).all(), (vol, temp, at)
        assert rt.phase(vol, temp) == "single_phase"


def test_95_vol_compiled_mixture_matches_adapter():
    rt = TP5Runtime()
    cm = compile_tp5_mixture(0.95)
    values = dict(zip(cm.property_names, cm.evaluate(-15.0), strict=True))
    at = rt.at(0.95, -15.0)
    for name in cm.property_names:
        assert values[name] == pytest.approx(at[name], rel=1e-12, abs=1e-15)
    assert np.isfinite(list(values.values())).all()


def test_at_many_matches_scalar_at_on_arbitrary_volume():
    rt = TP5Runtime()
    temps = np.array([-20.0, 0.0, 25.5, 80.0])
    values = rt.at_many(0.333, temps)
    for name in rt.property_names:
        scalar = np.array([rt.at(0.333, float(temp))[name] for temp in temps])
        np.testing.assert_allclose(values[name], scalar, rtol=1e-12, atol=1e-10, equal_nan=True)


def test_temperature_bounds_raise():
    rt = TP5Runtime()
    with pytest.raises(ValueError):
        rt.at(0.5, 130.0)
    with pytest.raises(ValueError):
        rt.at_many(0.5, np.array([25.0, 130.0]))


def test_at_many_masks_phase_invalid_nodes():
    """批量温度中相态无效节点必须置 NaN，有效节点保持有限。"""
    rt = TP5Runtime()
    values = rt.at_many(0.0, np.array([1.0, 101.0]))
    assert np.isfinite(values["rho"][0])
    assert np.isnan(values["rho"][1])
    assert np.isnan(values["h"][1])
    assert np.isnan(values["s"][1])
