"""数据包内 RuntimeTable 的节点吸附与非有限输入契约。"""

from __future__ import annotations

import importlib.util
import warnings

import numpy as np
import pytest

from egasp.data.egw_sr1 import SR1Runtime
from egasp.data.egw_tp5 import TP5Runtime

CASES = (
    (TP5Runtime, "egw_tp5_runtime.npz"),
    (SR1Runtime, "egw_sr1_runtime.npz"),
)


def _reader(runtime_cls, npz_name: str):
    package = runtime_cls().package
    path = package / "tables" / "runtime" / "runtime_reader.py"
    spec = importlib.util.spec_from_file_location(f"{runtime_cls.__name__}_reader_contract", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module.RuntimeTable(package / "tables" / "runtime" / npz_name)


@pytest.mark.parametrize(("runtime_cls", "npz_name"), CASES)
def test_exact_nodes_match_direct_values(runtime_cls, npz_name) -> None:
    reader = _reader(runtime_cls, npz_name)
    assert not hasattr(reader, "h_from_cp")
    failures = []
    for i, vol in enumerate(reader.vol_pct):
        for j, temp in enumerate(reader.T_C):
            direct = reader.values[i, :, j]
            if not np.isfinite(direct).all():
                continue
            sample = reader.sample(float(vol), float(temp))
            many = reader.at_many(i, np.array([float(temp)]))
            if not np.isfinite(list(sample.values())).all():
                failures.append(("sample", float(vol), float(temp)))
            if not np.isfinite([value[0] for value in many.values()]).all():
                failures.append(("at_many", float(vol), float(temp)))
    assert not failures, failures[:10]


@pytest.mark.parametrize(("runtime_cls", "npz_name"), CASES)
def test_nonfinite_inputs_return_nan_without_warnings(runtime_cls, npz_name) -> None:
    reader = _reader(runtime_cls, npz_name)
    for temp in (float("nan"), float("inf"), float("-inf")):
        sample = reader.sample(50.0, temp)
        assert not np.isfinite(list(sample.values())).any()

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        many = reader.at_many(10, np.array([25.0, float("inf")]))
    assert np.isfinite(many["rho"][0])
    assert not np.isfinite(many["rho"][1])
    assert not any("invalid value encountered in cast" in str(item.message) for item in caught)


@pytest.mark.parametrize(("runtime_cls", "npz_name"), CASES)
def test_out_of_range_sample_returns_nan(runtime_cls, npz_name) -> None:
    reader = _reader(runtime_cls, npz_name)
    for vol, temp in ((float("nan"), 25.0), (50.0, float("nan")), (-1.0, 25.0), (101.0, 25.0), (50.0, 130.0)):
        assert not np.isfinite(list(reader.sample(vol, temp).values())).any()


@pytest.mark.parametrize(("runtime_cls", "npz_name"), CASES)
def test_property_s_matches_entropy_table(runtime_cls, npz_name) -> None:
    reader = _reader(runtime_cls, npz_name)
    entropy = reader.property("s")
    assert entropy.shape == reader.s.shape == (21, 176)
    assert np.array_equal(entropy, reader.s, equal_nan=True)
    with pytest.raises(KeyError):
        reader.property("bogus")
