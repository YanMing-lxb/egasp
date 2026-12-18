"""SR-1 内嵌系数模型适配层回归测试。"""

from __future__ import annotations

import numpy as np
import pytest

from egasp import EGASP, compile_mixture, compile_tp5_mixture
from egasp.compiled import compile_sr1_mixture
from egasp.data import _egw_sr1
from egasp.data.egw_sr1 import SR1Runtime


def test_sr1_is_internal_only_not_public_top_level() -> None:
    import egasp

    assert "SR1Runtime" not in egasp.__all__
    assert "compile_sr1_mixture" not in egasp.__all__
    assert "DATASETS" not in egasp.__all__
    assert not hasattr(egasp, "SR1Runtime")
    assert not hasattr(egasp, "compile_sr1_mixture")
    assert not hasattr(egasp, "DATASETS")


def test_sr1_metadata_and_contract():
    rt = SR1Runtime()
    assert rt.metadata["version"] == "0.1.4"
    assert rt.metadata["dataset"]["id"] == "egw.sr1"
    assert rt.metadata["h_reference_c"] == 25.0
    assert rt.metadata["model_type"] == "coefficient"
    assert rt.property_names == ("rho", "mu", "cp", "k", "h", "s")
    assert rt.vol_pct.shape == (21,)
    assert rt.metadata["coverage"]["properties"].keys() == {"rho", "mu", "cp", "k", "h", "s"}
    assert rt.at(50.0, 25.0)["s"] == pytest.approx(-289.31815547751796)


def test_sr1_50_vol_values_and_reference_state():
    rt = SR1Runtime()
    at = rt.at(50.0, 25.0)
    assert at["rho"] == pytest.approx(1071.100834176477)
    assert at["mu"] == pytest.approx(0.003396950539316716)
    assert at["cp"] == pytest.approx(3300.01387274032)
    assert at["k"] == pytest.approx(0.36990045645392033)
    assert at["h"] == pytest.approx(-187512.75690335603)
    assert at["s"] == pytest.approx(-289.31815547751796)


def test_sr1_90_vol_endpoint_and_temperature_bounds():
    """90 vol% 是模型覆盖上界，质量↔体积往返不能掉到覆盖外。"""
    rt = SR1Runtime()
    assert rt.at(90.0, 25.0)["rho"] == pytest.approx(1118.3128583584803)
    roundtrip = rt.volume_fraction(rt.mass_fraction(90.0))
    assert rt.at(roundtrip, 25.0)["rho"] == pytest.approx(1118.3128583584803)
    assert rt.at(10.0, 25.0)["rho"] == pytest.approx(1011.6800986585134)
    with pytest.raises(ValueError):
        rt.at(90.0, 130.0)


def test_sr1_outside_coverage_is_nan():
    rt = SR1Runtime()
    assert not np.isfinite(list(rt.at(0.0, 25.0).values())).any()
    assert not np.isfinite(list(rt.at(5.0, 25.0).values())).any()
    assert not np.isfinite(list(rt.at(95.0, 25.0).values())).any()
    assert rt.phase(0.0, 25.0) == "single_phase"


def test_sr1_embedded_evaluator_and_adapter_agree_at_endpoints():
    rt = SR1Runtime()
    for vol in (10.0, 50.0, 90.0):
        w = rt.mass_fraction(vol)
        assert _egw_sr1.evaluate("rho", w, 25.0) == pytest.approx(rt.at(vol, 25.0)["rho"])
        assert _egw_sr1.evaluate("s", w, 25.0) == pytest.approx(rt.at(vol, 25.0)["s"])


def test_sr1_compiled_endpoint_matches_adapter():
    rt = SR1Runtime()
    cm = compile_sr1_mixture(90.0)
    values = dict(zip(cm.property_names, cm.evaluate(25.0), strict=True))
    assert values["rho"] == pytest.approx(rt.at(90.0, 25.0)["rho"])


def test_sr1_compiled_outside_coverage_is_nan():
    """编译视图对覆盖外浓度同样返回 NaN。"""
    cm = compile_sr1_mixture(0.0)
    values = dict(zip(cm.property_names, cm.evaluate(25.0), strict=True))
    assert not np.isfinite(values["rho"])
    assert not np.isfinite(values["h"])


def test_sr1_at_many_matches_scalar_at():
    rt = SR1Runtime()
    temps = np.array([0.0, 25.0, 80.0])
    values = rt.at_many(50.0, temps)
    for name in rt.property_names:
        scalar = np.array([rt.at(50.0, float(temp))[name] for temp in temps])
        np.testing.assert_allclose(values[name], scalar, rtol=1e-9, atol=1e-7, equal_nan=True)


def test_sr1_fb_props_and_default():
    sr1 = EGASP(dataset="sr1")
    mass, volume, freezing, boiling = sr1.fb_props(0.5)
    assert abs(mass - 0.5272704841435676) < 1e-12
    assert volume == 0.5
    assert freezing == pytest.approx(-37.0)
    assert boiling == pytest.approx(107.44)
    assert sr1.fb_props(0.0)[2:] == (0.0, 100.0)
    assert sr1.fb_props(1.0)[2:] == (None, None)

    assert EGASP().dataset == "tp5"
    assert EGASP().prop(25.0, 0.5, "rho") == pytest.approx(1064.7333959645464)
    assert sr1.prop(25.0, 0.5, "rho") == pytest.approx(1071.100834176477)


def test_compile_mixture_dataset_selection():
    tp5 = compile_tp5_mixture(50.0)
    sr1 = compile_sr1_mixture(50.0)
    assert tp5.dataset == "tp5"
    assert sr1.dataset == "sr1"
    assert tp5.property_names == sr1.property_names == ("rho", "mu", "cp", "k", "h", "s")
    assert sr1.s(25.0) == pytest.approx(-289.31815547751796)
    assert dict(zip(sr1.property_names, sr1.evaluate(25.0), strict=False))["rho"] == pytest.approx(1071.100834176477)
    assert compile_mixture(50.0) is tp5
    assert compile_mixture(50.0, "sr1") is sr1
    with pytest.raises(ValueError):
        compile_mixture(50.0, "unknown")
