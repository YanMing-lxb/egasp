"""相界单一口径回归：fb_props / phase / prop / props / state 的相态与有限性必须一致。

历史缺陷：适配层按 ``vol_pct`` 锚点插值相界，而内嵌模型 ``phase_status`` 按
``mass_pct`` 锚点插值，两者在线性插值下最多相差约 5×10⁻⁴ °C，导致边界附近
``state().phase == "phase_invalid"`` 但六物性仍全部有限（或相反）。
现在适配层转调模型导出的 ``phase_limits(w)``，全链路只有一套相界实现。
"""

from __future__ import annotations

import math

import pytest

from egasp import EGASP
from egasp.data import _egw_sr1, _egw_tp5
from egasp.data.runtime_adapter import SR1Runtime, TP5Runtime
from egasp.validate import TEMP_MAX, TEMP_MIN

PROPERTY_NAMES = ("rho", "mu", "cp", "k", "h", "s")
CASES = (
    ("tp5", TP5Runtime, _egw_tp5),
    ("sr1", SR1Runtime, _egw_sr1),
)


def _same_or_nan(a: float, b: float) -> bool:
    if math.isnan(a) or math.isnan(b):
        return math.isnan(a) and math.isnan(b)
    return a == b


@pytest.mark.parametrize(("dataset", "runtime_cls", "model"), CASES, ids=lambda v: v if isinstance(v, str) else None)
def test_adapter_phase_limits_delegates_to_model(dataset, runtime_cls, model) -> None:
    runtime = runtime_cls()
    for vol in (0.0, 0.0445, 0.12, 0.33, 0.5, 0.6, 0.85, 0.95, 1.0):
        mass = runtime.mass_fraction(vol)
        got = runtime.phase_limits(vol)
        expected = model.phase_limits(mass)
        assert _same_or_nan(got[0], expected[0]) and _same_or_nan(got[1], expected[1]), (dataset, vol, got, expected)


@pytest.mark.parametrize(("dataset", "runtime_cls", "model"), CASES, ids=lambda v: v if isinstance(v, str) else None)
def test_phase_invalid_never_returns_finite_properties(dataset, runtime_cls, model) -> None:
    """相界外 1e-6 °C：phase/prop/props/state 必须同判 phase_invalid 且物性全部 NaN。"""
    eg = EGASP(dataset)
    vols = (0.0, 0.0445, 0.1, 0.12, 0.2, 0.33, 0.5, 0.6, 0.75, 0.85, 0.95, 1.0)
    for vol in vols:
        mass, _, freezing, boiling = eg.fb_props(vol)
        assert mass == pytest.approx(runtime_cls().mass_fraction(vol))
        for boundary, delta in ((freezing, -1e-6), (boiling, +1e-6)):
            if boundary is None or not math.isfinite(boundary):
                continue
            temp = boundary + delta
            if not (TEMP_MIN <= temp <= TEMP_MAX):
                continue
            state = eg.state(temp, query_value=vol)
            assert state.phase == "phase_invalid", (dataset, vol, temp, state)
            assert eg.phase(temp, query_value=vol) == "phase_invalid"
            values = eg.props(temp, query_value=vol)
            named = dict(zip(PROPERTY_NAMES, values[4:], strict=True))
            for name in PROPERTY_NAMES:
                assert math.isnan(state[name]), (dataset, vol, temp, name, state[name])
                assert math.isnan(named[name]), (dataset, vol, temp, name, named[name])
                assert math.isnan(eg.prop(temp, vol, name)), (dataset, vol, temp, name)
            assert all(math.isnan(v) for v in state.derived().values())


def test_reported_tp5_boundary_case_is_consistent() -> None:
    """复现原缺陷：0.0445 vol% 冰点下方 1e-6 °C 不得再出现“phase_invalid 但物性有限”。"""
    eg = EGASP()
    freezing = eg.fb_props(0.0445).freezing
    assert freezing is not None
    state = eg.state(freezing - 1e-6, query_value=0.0445)
    assert state.phase == "phase_invalid"
    assert all(math.isnan(v) for v in state.props)


@pytest.mark.parametrize(("dataset", "runtime_cls", "model"), CASES, ids=lambda v: v if isinstance(v, str) else None)
def test_single_phase_boundary_stays_single_phase(dataset, runtime_cls, model) -> None:
    """相界内 1e-6 °C 必须判 single_phase；TP5 全覆盖时六物性全部有限。"""
    eg = EGASP(dataset)
    for vol in (0.0445, 0.33, 0.5, 0.85):
        _, _, freezing, boiling = eg.fb_props(vol)
        for boundary, delta in ((freezing, +1e-6), (boiling, -1e-6)):
            assert boundary is not None
            temp = boundary + delta
            if not (TEMP_MIN <= temp <= TEMP_MAX):
                continue
            state = eg.state(temp, query_value=vol)
            assert state.phase == "single_phase", (dataset, vol, temp, state)
            assert eg.phase(temp, query_value=vol) == "single_phase"
            if dataset == "tp5":
                # SR1 的逐物性覆盖边界比相界更窄，物性有限性由覆盖掩码决定，不在此断言。
                assert all(math.isfinite(v) for v in state.props), (dataset, vol, temp, state)
