"""SR-1 与 TP5 同构数据源的回归测试。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

from egasp import EGASP, compile_mixture, compile_sr1_mixture, compile_tp5_mixture
from egasp.data.egw_sr1 import SR1Runtime


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _reader():
    package = SR1Runtime().package
    return _load_module(
        "egw_sr1_runtime_reader_test",
        package / "tables" / "runtime" / "runtime_reader.py",
    ).RuntimeTable(package / "tables" / "runtime" / "egw_sr1_runtime.npz")


def test_sr1_metadata_and_contract():
    rt = SR1Runtime()
    assert rt.metadata["schema"] == "runtime_table/4"
    assert rt.metadata["version"] == "0.1.4"
    assert rt.metadata["dataset"]["id"] == "egw.sr1"
    assert rt.metadata["h_reference_c"] == 25.0
    assert rt.property_names == ("rho", "mu", "cp", "k", "h", "s")
    assert rt.property("rho").shape == (21, 176)
    assert rt.property("s").shape == (21, 176)
    assert rt.at(50.0, 25.0)["s"] == pytest.approx(-289.31883)
    assert rt.quality_envelope("s").shape == (21, 2)
    assert rt.metadata["arrays"]["values"]["shape"] == [21, 5, 176]


def test_sr1_50_vol_values_and_h_zero():
    rt = SR1Runtime()
    at = rt.at(50.0, 25.0)
    assert at["rho"] == pytest.approx(1071.11)
    assert at["mu"] == pytest.approx(0.00339)
    assert at["cp"] == pytest.approx(3300.0)
    assert at["k"] == pytest.approx(0.37)
    # 总表 h 为 T0=25 °C 离线绝对基准 h0。
    assert at["h"] == pytest.approx(-187512.959)
    assert at["s"] == pytest.approx(-289.31883)


def test_sr1_90_vol_endpoint_and_temperature_bounds():
    """90 vol% 是表覆盖上界，质量↔体积往返的 ulp 误差不能把它插进 95 vol% 空列。"""
    rt = SR1Runtime()
    assert rt.at(90.0, 25.0)["rho"] == pytest.approx(1118.32)
    roundtrip = rt.volume_fraction(rt.mass_fraction(90.0))
    assert rt.at(roundtrip, 25.0)["rho"] == pytest.approx(1118.32)
    assert rt.at(10.0, 25.0)["rho"] == pytest.approx(1011.69)
    with pytest.raises(ValueError):
        rt.at(90.0, 130.0)


def test_sr1_table_outside_coverage_is_nan():
    rt = SR1Runtime()
    assert not np.isfinite(list(rt.at(0.0, 25.0).values())).any()
    assert not np.isfinite(list(rt.at(5.0, 25.0).values())).any()
    assert rt.quality(0.0, 25.0, "rho") == "no_data"
    assert rt.phase(0.0, 25.0) == "single_phase"


def test_sr1_runtime_reader_uses_same_endpoint_snap():
    """包内 RuntimeTable 的 sample 必须与适配层、evaluator 一致。"""
    reader = _reader()
    assert not hasattr(reader, "h_from_cp")
    at10 = reader.sample(10.0, 25.0)
    at90 = reader.sample(90.0, 25.0)
    assert at10["rho"] == pytest.approx(1011.69)
    assert at90["rho"] == pytest.approx(1118.32)
    assert np.isfinite(list(at10.values())).all()
    assert np.isfinite(list(at90.values())).all()
    assert np.isfinite(list(reader.sample(90.0, 125.0).values())).all()


def test_sr1_evaluator_and_adapter_agree_at_endpoints():
    package = SR1Runtime().package
    evaluator = _load_module("egw_sr1_evaluate_test", package / "equation" / "evaluate.py")
    rt = SR1Runtime()
    for vol in (10.0, 90.0):
        w = rt.mass_fraction(vol)
        assert evaluator.evaluate("rho", w, 25.0) == pytest.approx(rt.at(vol, 25.0)["rho"])


def test_sr1_compiled_endpoint_matches_adapter():
    rt = SR1Runtime()
    cm = compile_sr1_mixture(90.0)
    values = dict(zip(cm.property_names, cm.evaluate(25.0), strict=True))
    assert values["rho"] == pytest.approx(rt.at(90.0, 25.0)["rho"])


def test_sr1_compiled_outside_coverage_is_nan():
    """编译表对覆盖外浓度节点同样按掩码返回 NaN。"""
    cm = compile_sr1_mixture(0.0)
    values = dict(zip(cm.property_names, cm.evaluate(25.0), strict=True))
    assert not np.isfinite(values["rho"])
    assert not np.isfinite(values["h"])


def test_sr1_exact_nodes_never_return_nan_when_direct_row_is_valid():
    rt = SR1Runtime()
    wrong = 0
    for i, vol in enumerate(rt.vol_pct):
        for j, temp in enumerate(rt.T_C):
            if not np.isfinite(rt._values[i, :, j]).all():
                continue
            if not np.isfinite(list(rt.at(float(vol), float(temp)).values())).all():
                wrong += 1
    assert wrong == 0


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
    assert sr1.prop(25.0, 0.5, "rho") == pytest.approx(1071.11)


def test_compile_mixture_dataset_selection():
    tp5 = compile_tp5_mixture(50.0)
    sr1 = compile_sr1_mixture(50.0)
    assert tp5.dataset == "tp5"
    assert sr1.dataset == "sr1"
    assert tp5.table.shape == sr1.table.shape == (6, 176)
    assert sr1.s(25.0) == pytest.approx(-289.31883)
    assert dict(zip(sr1.property_names, sr1.evaluate(25.0), strict=False))["rho"] == pytest.approx(1071.11)
    assert compile_mixture(50.0) is tp5
    assert compile_mixture(50.0, "sr1") is sr1
    with pytest.raises(ValueError):
        compile_mixture(50.0, "unknown")


def test_sr1_evaluator_cache_keyed_by_npz_path(tmp_path):
    """求值器缓存键必须纳入 npz 绝对路径，换副本路径时能正确刷新。"""
    package = SR1Runtime().package
    evaluator = _load_module("egw_sr1_evaluate_cache_test", package / "equation" / "evaluate.py")
    src = package / "tables" / "runtime" / "egw_sr1_runtime.npz"

    data1 = evaluator._data()
    assert evaluator._CACHE["path"] == str(src.resolve())

    copy = tmp_path / "copy.npz"
    copy.write_bytes(src.read_bytes())
    data2 = evaluator._data(copy)
    assert evaluator._CACHE["path"] == str(copy.resolve())
    assert data2["values"].shape == data1["values"].shape

    evaluator._data()
    assert evaluator._CACHE["path"] == str(src.resolve())
