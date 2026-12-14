"""RuntimeAdapter 非有限输入契约：NaN/Inf 一律 InvalidInputError，有限越界仍 ValueError。"""

from __future__ import annotations

import shutil

import numpy as np
import pytest

from egasp.data.egw_sr1 import SR1Runtime
from egasp.data.egw_tp5 import TP5Runtime
from egasp.exceptions import EGASPError, InvalidInputError, RuntimeDataError

RUNTIMES = (TP5Runtime, SR1Runtime)


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_at_rejects_nonfinite_temperature(runtime_cls, bad) -> None:
    rt = runtime_cls()
    with pytest.raises(InvalidInputError):
        rt.at(50.0, bad)


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
def test_at_many_rejects_nonfinite_temperature(runtime_cls) -> None:
    rt = runtime_cls()
    with pytest.raises(InvalidInputError):
        rt.at_many(50.0, np.array([25.0, float("nan")]))


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_quality_and_phase_reject_nonfinite_temperature(runtime_cls, bad) -> None:
    rt = runtime_cls()
    with pytest.raises(InvalidInputError):
        rt.quality(50.0, bad, "rho")
    with pytest.raises(InvalidInputError):
        rt.phase(50.0, bad)


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_phase_limits_rejects_nonfinite_concentration(runtime_cls, bad) -> None:
    rt = runtime_cls()
    with pytest.raises(InvalidInputError):
        rt.phase_limits(bad)


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_h_paths_reject_nonfinite_temperature(runtime_cls, bad) -> None:
    rt = runtime_cls()
    with pytest.raises(InvalidInputError):
        rt.h_interp(50.0, bad)
    with pytest.raises(InvalidInputError):
        rt.h_from_cp(50.0, bad)


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
def test_finite_out_of_range_still_value_error(runtime_cls) -> None:
    rt = runtime_cls()
    with pytest.raises(ValueError):
        rt.at(50.0, 130.0)
    with pytest.raises(ValueError):
        rt.h_from_cp(50.0, 130.0)


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_fraction_conversions_reject_nonfinite(runtime_cls, bad) -> None:
    rt = runtime_cls()
    with pytest.raises(InvalidInputError):
        rt.mass_fraction(bad)
    with pytest.raises(InvalidInputError):
        rt.volume_fraction(bad)


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
def test_fraction_conversions_reject_out_of_range(runtime_cls) -> None:
    rt = runtime_cls()
    with pytest.raises(ValueError):
        rt.mass_fraction(-1.0)
    with pytest.raises(ValueError):
        rt.mass_fraction(101.0)
    with pytest.raises(ValueError):
        rt.volume_fraction(-0.1)
    with pytest.raises(ValueError):
        rt.volume_fraction(1.1)


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
def test_fraction_conversions_accept_arrays(runtime_cls) -> None:
    rt = runtime_cls()
    mass = rt.mass_fraction(np.array([0.0, 50.0, 100.0]))
    assert mass.shape == (3,)
    volume = rt.volume_fraction(mass)
    assert volume.shape == (3,)
    assert volume.tolist() == pytest.approx([0.0, 50.0, 100.0])


def test_corrupt_values_shape_is_rejected(tmp_path, monkeypatch) -> None:
    source = TP5Runtime().package
    package = tmp_path / "egw-tp5"
    shutil.copytree(source, package)
    runtime = package / "tables" / "runtime" / TP5Runtime._RUNTIME_NPZ
    with np.load(runtime) as data:
        payload = {name: data[name] for name in data.files}
    payload["values"] = payload["values"][:, :, :-1]
    np.savez(runtime, **payload)
    monkeypatch.delenv(TP5Runtime._ENV_VAR, raising=False)

    with pytest.raises(RuntimeDataError, match="values shape mismatch") as exc:
        TP5Runtime(package=package)
    assert isinstance(exc.value, EGASPError)


def test_missing_package_is_runtime_data_error(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv(TP5Runtime._ENV_VAR, raising=False)
    with pytest.raises(RuntimeDataError) as exc:
        TP5Runtime(package=tmp_path / "does-not-exist")
    assert isinstance(exc.value, EGASPError)
