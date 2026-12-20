"""标量快路径与 numpy 可选性契约：标量/向量一致、缺 numpy 时标量全通。"""

from __future__ import annotations

import math
import os
import subprocess
import sys

import numpy as np
import pytest

from egasp import EGASP, InvalidInputError
from egasp.compiled import compile_mixture
from egasp.data.runtime_adapter import SR1Runtime, TP5Runtime

RUNTIMES = (TP5Runtime, SR1Runtime)


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
def test_scalar_and_vector_paths_agree(runtime_cls) -> None:
    rt = runtime_cls()
    points = [(0.5, 25.0), (0.2, 50.0), (0.8, -10.0), (0.0, 1.0)]
    for vol, temp in points:
        scalar = rt.at(vol, temp)
        vector = rt.at_many(vol, np.array([temp]))
        for name in rt.property_names:
            a, b = scalar[name], vector[name][0]
            if math.isnan(a) or math.isnan(b):
                assert math.isnan(a) and math.isnan(b), (vol, temp, name, a, b)
                continue
            # 标量路径为源模型 cheb_tensor 的逐项求和，向量路径为 numpy 矩阵乘；
            # 两者求和次序不同：TP5 一致到 ~1e-15，SR1 因系数条件数放大到 ~1e-7 相对差。
            assert a == pytest.approx(b, rel=1e-7, abs=1e-9), (vol, temp, name, a, b)


@pytest.mark.parametrize("runtime_cls", RUNTIMES)
def test_evaluate_props_matches_single_evaluate(runtime_cls) -> None:
    rt = runtime_cls()
    module = runtime_cls._MODEL_MODULE
    assert module is not None
    for vol, temp in ((0.33, 25.0), (0.9, 80.0), (0.0, 101.0)):
        mass = rt.mass_fraction(vol)
        batch = module.evaluate_props(mass, temp)
        for name in rt.property_names:
            single = module.evaluate(name, mass, temp)
            if math.isnan(single):
                assert math.isnan(batch[name]), (vol, temp, name)
            else:
                assert batch[name] == pytest.approx(single, rel=1e-13, abs=1e-13)


def test_scalar_interfaces_return_python_float() -> None:
    eg = EGASP()
    rho = eg.prop(25.0, 0.5, "rho")
    assert isinstance(rho, float)
    cm = compile_mixture(0.5)
    assert isinstance(cm.prop("rho", 25.0), float)
    assert isinstance(cm.rho(25.0), float)
    values = cm.to_dict(25.0)
    assert all(isinstance(value, float) for value in values.values())
    # 数组（含 0 维数组）仍走向量语义
    assert cm.rho(np.float64(25.0)) == pytest.approx(rho, rel=1e-9)
    vector = cm.rho(np.array([25.0, 30.0]))
    assert vector.shape == (2,)
    assert isinstance(eg.prop(np.array([25.0, 30.0]), 0.5, "rho"), np.ndarray)


def test_scalar_prop_rejects_invalid_inputs() -> None:
    eg = EGASP()
    with pytest.raises(InvalidInputError):
        eg.prop(float("nan"), 0.5, "rho")
    with pytest.raises(InvalidInputError):
        eg.prop(25.0, float("inf"), "rho")
    with pytest.raises(InvalidInputError):
        eg.prop(25.0, 0.5, "unknown")
    with pytest.raises(InvalidInputError):
        eg.prop(25.0, 0.5, np.array(["rho", "mu"]))
    with pytest.raises(InvalidInputError):
        TP5Runtime().prop_scalar("bogus", 0.5, 25.0)
    with pytest.raises(InvalidInputError):
        TP5Runtime().prop_scalar(np.array(["rho"]), 0.5, 25.0)


def test_integer_overflow_is_invalid_input_error() -> None:
    """超出 float 范围的整数在所有公开标量入口统一收口为 InvalidInputError。"""
    huge = 10**400
    eg = EGASP()
    rt = TP5Runtime()
    cm = compile_mixture(0.5)
    calls = (
        lambda: eg.prop(huge, 0.5, "rho"),
        lambda: eg.prop(25.0, huge, "rho"),
        lambda: eg.props(huge, "volume", 0.5),
        lambda: eg.props(25.0, "volume", huge),
        lambda: eg.state(25.0, "volume", huge),
        lambda: eg.fb_props(huge),
        lambda: eg.phase(25.0, "volume", huge),
        lambda: eg.derived(huge, "volume", 0.5),
        lambda: compile_mixture(huge),
        lambda: cm.prop("rho", huge),
        lambda: cm.to_dict(huge),
        lambda: cm.evaluate(huge),
        lambda: rt.at(0.5, huge),
        lambda: rt.at(huge, 25.0),
        lambda: rt.prop_scalar("rho", 0.5, huge),
        lambda: rt.prop_scalar("rho", huge, 25.0),
        lambda: rt.props_scalar(0.5, huge),
        lambda: rt.phase(0.5, huge),
        lambda: rt.phase_limits(huge),
        lambda: rt.mass_fraction(huge),
        lambda: rt.volume_fraction(huge),
    )
    for call in calls:
        with pytest.raises(InvalidInputError):
            call()


def _run_without_numpy(tmp_path, repo_root, code: str) -> subprocess.CompletedProcess[str]:
    prelude = (
        "import sys\n"
        "class _BlockNumpy:\n"
        "    def find_spec(self, name, path=None, target=None):\n"
        "        if name == 'numpy' or name.startswith('numpy.'):\n"
        "            raise ImportError('numpy blocked for test')\n"
        "        return None\n"
        "sys.meta_path.insert(0, _BlockNumpy())\n"
    )
    env = dict(os.environ)
    env["PYTHONPATH"] = str(repo_root / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONUTF8"] = "1"
    return subprocess.run(
        [sys.executable, "-c", prelude + code],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )


def test_scalar_workflow_runs_without_numpy(tmp_path, repo_root) -> None:
    code = """
import math
import sys
import egasp
from egasp import EGASP
from egasp.compiled import compile_tp5_mixture
from egasp.data.runtime_adapter import TP5Runtime
from egasp.data import _egw_tp5
from egasp.spreadsheet_bridge import evaluate_property

assert "numpy" not in sys.modules
eg = EGASP()
rho = eg.prop(25.0, 0.5, "rho")
assert abs(rho - 1064.7333959645464) < 1e-9
vals = eg.props(25, "volume", 0.5)
assert vals[4] == rho and vals[0] == 0.5272704841435676
assert eg.props(298.15, "volume", 0.5, temp_unit="K")[5] == vals[5]
st = eg.state(25, "volume", 0.5)
assert st.rho == rho and st["phase"] == "single_phase" and st.as_dict()["cp"] == st.cp
assert abs(eg.derived(25, "volume", 0.5)["nu"] - st.mu / st.rho) < 1e-18
assert eg.fb_props(0.5)[2] == -37.491
status, value = evaluate_property(1, 1, 0.5, 25.0, 1)
assert status == 1 and value == rho
cm = compile_tp5_mixture(0.5)
assert abs(cm.prop("k", 25.0) - eg.prop(25.0, 0.5, "k")) < 1e-15
assert cm.to_dict(25.0)["h"] == eg.props(25, "volume", 0.5)[8]
for call in (
    lambda: cm.evaluate(25.0),
    lambda: cm.rho([25.0]),
    lambda: eg.prop([25.0, 30.0], 0.5, "rho"),
    lambda: TP5Runtime().at_many(0.5, [25.0]),
):
    try:
        call()
    except ImportError as exc:
        assert "numpy" in str(exc)
    else:
        raise AssertionError("array path must require numpy")
# 数组/批量接口缺 numpy 时内嵌模块退化为纯 Python 列表
w = eg.fb_props(0.5)[0]
many = _egw_tp5.evaluate_many("rho", [w], [25.0])
assert isinstance(many, list) and abs(many[0] - rho) < 1e-9
assert "numpy" not in sys.modules
print("OK")
"""
    result = _run_without_numpy(tmp_path, repo_root, code)
    assert result.returncode == 0, result.stderr
    assert "OK" in result.stdout
