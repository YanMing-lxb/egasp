"""RuntimeAdapter 输入与内嵌模型契约：NaN/Inf 一律 InvalidInputError，有限越界仍 ValueError。"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from egasp.data import _egw_tp5
from egasp.data.runtime_adapter import SR1Runtime, TP5Runtime
from egasp.exceptions import EGASPError, InvalidInputError, RuntimeDataError

RUNTIMES = (TP5Runtime, SR1Runtime)


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_at_rejects_nonfinite_temperature(runtime_cls, bad) -> None:
    rt = runtime_cls()
    with pytest.raises(InvalidInputError):
        rt.at(0.5, bad)


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
def test_at_many_rejects_nonfinite_temperature(runtime_cls) -> None:
    rt = runtime_cls()
    with pytest.raises(InvalidInputError):
        rt.at_many(0.5, np.array([25.0, float("nan")]))


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
def test_at_many_accepts_scalar_and_empty(runtime_cls) -> None:
    rt = runtime_cls()
    scalar = rt.at_many(0.5, 25.0)
    assert scalar["rho"].shape == (1,)
    # 标量快路径（纯 Python Chebyshev）与向量路径（numpy einsum）求和次序不同，
    # 允许 ~1e-10 相对浮点差；物理与下游数值不受影响。
    assert scalar["rho"][0] == pytest.approx(rt.at(0.5, 25.0)["rho"], rel=1e-9)
    empty = rt.at_many(0.5, np.array([]))
    assert empty["rho"].shape == (0,)
    with pytest.raises(InvalidInputError):
        rt.at_many(0.5, np.zeros((2, 2)))


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_phase_rejects_nonfinite_temperature(runtime_cls, bad) -> None:
    rt = runtime_cls()
    with pytest.raises(InvalidInputError):
        rt.phase(0.5, bad)


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_phase_limits_rejects_nonfinite_concentration(runtime_cls, bad) -> None:
    rt = runtime_cls()
    with pytest.raises(InvalidInputError):
        rt.phase_limits(bad)


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
def test_finite_out_of_range_still_value_error(runtime_cls) -> None:
    rt = runtime_cls()
    with pytest.raises(ValueError):
        rt.at(0.5, 130.0)
    with pytest.raises(ValueError):
        rt.at(-0.1, 25.0)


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
        rt.mass_fraction(-0.1)
    with pytest.raises(ValueError):
        rt.mass_fraction(1.1)
    with pytest.raises(ValueError):
        rt.volume_fraction(-0.1)
    with pytest.raises(ValueError):
        rt.volume_fraction(1.1)


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
def test_fraction_conversions_accept_arrays(runtime_cls) -> None:
    rt = runtime_cls()
    mass = rt.mass_fraction(np.array([0.0, 0.5, 1.0]))
    assert mass.shape == (3,)
    volume = rt.volume_fraction(mass)
    assert volume.shape == (3,)
    assert volume.tolist() == pytest.approx([0.0, 0.5, 1.0])


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
def test_bool_and_string_inputs_rejected(runtime_cls) -> None:
    """布尔/字符串/对象数组不是标量实数，所有入口统一 InvalidInputError。"""
    rt = runtime_cls()
    for bad in (True, False, "0.5", np.array([True, False]), np.array(["0.5"])):
        with pytest.raises(InvalidInputError):
            rt.mass_fraction(bad)
        with pytest.raises(InvalidInputError):
            rt.volume_fraction(bad)
    with pytest.raises(InvalidInputError):
        rt.at(0.5, True)
    with pytest.raises(InvalidInputError):
        rt.at_many(0.5, "25")
    with pytest.raises(InvalidInputError):
        rt.phase_limits(True)
    with pytest.raises(InvalidInputError):
        rt.phase(True, 25.0)


def _with_fake_model(monkeypatch: pytest.MonkeyPatch, model: object) -> None:
    monkeypatch.setattr(
        TP5Runtime,
        "_MODEL_MODULE",
        SimpleNamespace(
            _load_embedded=lambda: model,
            phase_limits=lambda w: (float("nan"), float("nan")),
        ),
    )


def test_missing_phase_limits_interface_is_runtime_data_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """内嵌模型缺少 phase_limits 导出时必须按契约损坏在构造期收口。"""
    model = dict(_egw_tp5._load_embedded())  # noqa: SLF001
    monkeypatch.setattr(
        TP5Runtime,
        "_MODEL_MODULE",
        SimpleNamespace(_load_embedded=lambda: model),
    )
    with pytest.raises(RuntimeDataError):
        TP5Runtime()


def test_decode_failure_is_runtime_data_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom():
        raise RuntimeError("checksum mismatch")

    monkeypatch.setattr(TP5Runtime, "_MODEL_MODULE", SimpleNamespace(_load_embedded=boom))
    with pytest.raises(RuntimeDataError) as exc:
        TP5Runtime()
    assert isinstance(exc.value, EGASPError)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("version", ""),
        ("dataset", {}),
        ("properties", {}),
        ("phase_surface", {}),
        ("h_reference_c", "25.0"),
        ("h_reference_c", None),
        ("s_reference_c", True),
        ("s_reference_c", float("nan")),
    ],
)
def test_corrupt_embedded_metadata_is_runtime_data_error(
    monkeypatch: pytest.MonkeyPatch, key: str, value: object
) -> None:
    model = dict(_egw_tp5._load_embedded())  # noqa: SLF001 - 同包内嵌模型
    model[key] = value
    _with_fake_model(monkeypatch, model)
    with pytest.raises(RuntimeDataError):
        TP5Runtime()


def test_inconsistent_phase_surface_is_runtime_data_error(monkeypatch: pytest.MonkeyPatch) -> None:
    model = dict(_egw_tp5._load_embedded())  # noqa: SLF001
    surface = dict(model["phase_surface"])
    surface["freezing_c"] = surface["freezing_c"][:-1]
    model["phase_surface"] = surface
    _with_fake_model(monkeypatch, model)
    with pytest.raises(RuntimeDataError):
        TP5Runtime()
