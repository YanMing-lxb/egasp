"""EGW-TP5 方程求值器的 dh/ds 积分区间回归。"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_EVAL_PATH = ROOT / "src" / "egasp" / "data" / "egw-tp5" / "equation" / "evaluate.py"
_SPEC = importlib.util.spec_from_file_location("egw_tp5_equation_evaluate", _EVAL_PATH)
evaluator = importlib.util.module_from_spec(_SPEC)
assert _SPEC.loader is not None
_SPEC.loader.exec_module(evaluator)

MODEL = evaluator.load_model()
CP = MODEL["properties"]["cp"]


def _cp(w: float, t_c: float) -> float:
    return float(evaluator.evaluate(CP, w, t_c))


@pytest.mark.parametrize("w", [0.0, 0.3, 0.5, 0.9])
@pytest.mark.parametrize(
    "t_c",
    [124.5, 30.5, 25.5, 24.5, 20.5, 0.5, -0.5, -49.5, 24.0, 20.0, -50.0, -49.0],
)
def test_integral_matches_documented_one_degree_grid(w, t_c):
    """积分断点必须是 [t_c, 相邻整数节点..., 25] 或 [25, 整数节点..., t_c]，不得从 int(t_c) 起算。"""
    if t_c > evaluator.T0_C:
        nodes = [evaluator.T0_C, *(float(t) for t in range(math.ceil(evaluator.T0_C) + 1, math.ceil(t_c))), t_c]
    elif t_c < evaluator.T0_C:
        nodes = [t_c, *(float(t) for t in range(math.ceil(t_c), math.ceil(evaluator.T0_C))), evaluator.T0_C]
    else:
        nodes = [t_c]
    nodes = sorted(set(nodes))
    ref_dh = ref_ds = 0.0
    for t0, t1 in zip(nodes, nodes[1:], strict=False):
        cp0, cp1 = _cp(w, t0), _cp(w, t1)
        ref_dh += 0.5 * (cp0 + cp1) * (t1 - t0)
        ref_ds += 0.5 * (cp0 / (t0 + 273.15) + cp1 / (t1 + 273.15)) * (t1 - t0)
    sign = 1.0 if t_c > evaluator.T0_C else -1.0
    dh, ds = evaluator._trapezoid_cp(MODEL, w, t_c)
    assert dh == pytest.approx(sign * ref_dh, abs=1e-9, rel=0.0)
    assert ds == pytest.approx(sign * ref_ds, abs=1e-12, rel=0.0)


@pytest.mark.parametrize("t_c", [125.0, 30.3, 25.5, 25.0, 24.5, 20.5, 0.5, -0.5, -49.5, -50.0])
def test_integral_symmetric_against_dense_numeric_reference(t_c):
    """1 °C 网格梯形积分与细网格数值积分在离散误差内一致。"""
    w = 0.3
    dh, ds = evaluator._trapezoid_cp(MODEL, w, t_c)
    n = max(1, int(abs(t_c - evaluator.T0_C) * 500))
    ts = [evaluator.T0_C + (t_c - evaluator.T0_C) * i / n for i in range(n + 1)]
    cps = [_cp(w, t) for t in ts]
    ref_dh = ref_ds = 0.0
    for i in range(1, len(ts)):
        dt = ts[i] - ts[i - 1]
        ref_dh += 0.5 * (cps[i - 1] + cps[i]) * dt
        ref_ds += 0.5 * (cps[i - 1] / (ts[i - 1] + 273.15) + cps[i] / (ts[i] + 273.15)) * dt
    assert dh == pytest.approx(ref_dh, rel=5e-4, abs=1e-3)
    assert ds == pytest.approx(ref_ds, rel=5e-4, abs=1e-5)


def test_reference_temperature_returns_zero():
    assert evaluator._trapezoid_cp(MODEL, 0.3, evaluator.T0_C) == (0.0, 0.0)


def test_checked_and_all_entries_agree_for_non_integer_temperature():
    w, t_c = 0.3, 20.5
    values = evaluator.evaluate_all(w, t_c, model=MODEL)
    assert evaluator.evaluate_checked("dh", w, t_c, model=MODEL) == pytest.approx(values["dh"], rel=1e-12)
    assert evaluator.evaluate_checked("ds", w, t_c, model=MODEL) == pytest.approx(values["ds"], rel=1e-12)
