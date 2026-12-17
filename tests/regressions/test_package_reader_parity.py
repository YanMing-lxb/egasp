"""内嵌系数模型与主包 RuntimeAdapter 的数值一致性回归。"""

from __future__ import annotations

import numpy as np
import pytest

from egasp.compiled import get_runtime
from egasp.data import _egw_sr1, _egw_tp5

CASES = [("tp5", _egw_tp5), ("sr1", _egw_sr1)]


@pytest.mark.parametrize(("dataset", "module"), CASES)
def test_embedded_model_and_adapter_agree(dataset: str, module) -> None:
    runtime = get_runtime(dataset)
    compared = 0
    for vol in (10.0, 30.0, 50.0, 70.0, 90.0):
        w = runtime.mass_fraction(vol)
        for temp in (-20.0, 25.0, 75.0):
            adapter_values = runtime.at(vol, temp)
            for name, expected in adapter_values.items():
                actual = module.evaluate(name, w, temp)
                if np.isfinite(expected) and np.isfinite(actual):
                    assert actual == pytest.approx(expected, rel=1e-9, abs=1e-7)
                    compared += 1
                else:
                    assert np.isnan(expected) and np.isnan(actual)
    assert compared > 0
