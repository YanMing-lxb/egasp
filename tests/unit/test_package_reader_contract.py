"""内嵌系数模型的非有限输入与越界契约。"""

from __future__ import annotations

import warnings

import numpy as np
import pytest

from egasp.data import _egw_sr1, _egw_tp5
from egasp.data.egw_sr1 import SR1Runtime
from egasp.data.egw_tp5 import TP5Runtime

CASES = (
    (TP5Runtime, _egw_tp5),
    (SR1Runtime, _egw_sr1),
)


@pytest.mark.parametrize(("runtime_cls", "module"), CASES)
def test_nonfinite_inputs_return_nan_without_warnings(runtime_cls, module) -> None:
    runtime = runtime_cls()
    w = runtime.mass_fraction(50.0)
    for temp in (float("nan"), float("inf"), float("-inf")):
        for name in runtime.property_names:
            assert not np.isfinite(module.evaluate(name, w, temp))

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        many = module.evaluate_all_many(w, np.array([25.0, float("inf")]))
    assert np.isfinite(many["rho"][0])
    assert not np.isfinite(many["rho"][1])
    assert not any("invalid value encountered in cast" in str(item.message) for item in caught)


@pytest.mark.parametrize(("runtime_cls", "module"), CASES)
def test_out_of_domain_returns_nan(runtime_cls, module) -> None:
    runtime = runtime_cls()
    for w, temp in ((-0.1, 25.0), (1.1, 25.0), (0.5, 130.0), (0.5, -60.0)):
        for name in runtime.property_names:
            assert not np.isfinite(module.evaluate(name, w, temp))


@pytest.mark.parametrize(("runtime_cls", "module"), CASES)
def test_vectorized_matches_scalar(runtime_cls, module) -> None:
    runtime = runtime_cls()
    w = runtime.mass_fraction(50.0)
    temps = np.array([-20.0, 25.0, 80.0])
    for name in runtime.property_names:
        many = module.evaluate_many(name, w, temps)
        scalar = np.array([module.evaluate(name, w, float(t)) for t in temps])
        np.testing.assert_allclose(many, scalar, rtol=1e-9, atol=1e-7, equal_nan=True)


@pytest.mark.parametrize(("runtime_cls", "module"), CASES)
def test_unknown_property_raises_key_error(runtime_cls, module) -> None:
    runtime = runtime_cls()
    with pytest.raises(KeyError):
        module.evaluate("bogus", runtime.mass_fraction(50.0), 25.0)
