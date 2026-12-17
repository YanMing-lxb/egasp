"""TP5 / SR-1 双数据源隔离与适配层一致性回归。"""

from __future__ import annotations

import pytest

from egasp import EGASP
from egasp.compiled import clear_runtime_cache, compile_sr1_mixture, compile_tp5_mixture, get_runtime


def test_dataset_switch_does_not_cross_contaminate() -> None:
    clear_runtime_cache()
    tp5 = get_runtime("tp5")
    sr1 = get_runtime("sr1")
    assert tp5 is not sr1
    assert tp5.metadata["dataset"]["id"] == "egw.tp5"
    assert sr1.metadata["dataset"]["id"] == "egw.sr1"
    assert compile_tp5_mixture(50.0) is not compile_sr1_mixture(50.0)
    assert compile_tp5_mixture(50.0).dataset == "tp5"
    assert compile_sr1_mixture(50.0).dataset == "sr1"
    assert compile_tp5_mixture(50.0).rho(25.0) != pytest.approx(compile_sr1_mixture(50.0).rho(25.0), rel=1e-6)


@pytest.mark.parametrize("dataset", ["tp5", "sr1"])
def test_compiled_matches_runtime_at_nodes(dataset: str) -> None:
    runtime = get_runtime(dataset)
    eg = EGASP(dataset)
    volume = 50.0
    for temp in (25.0, 80.0):
        at = runtime.at(volume, temp)
        for name in ("rho", "mu", "cp", "k", "h", "s"):
            assert eg.prop(temp, volume / 100.0, name) == pytest.approx(at[name], rel=1e-12, abs=1e-12)


def test_egasp_dataset_attribute_and_cache_isolation() -> None:
    assert EGASP("tp5").dataset == "tp5"
    assert EGASP("sr1").dataset == "sr1"
    with pytest.raises(ValueError):
        EGASP("unknown")
