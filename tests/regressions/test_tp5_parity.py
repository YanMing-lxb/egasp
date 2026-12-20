"""EGW-TP5 内嵌系数模型适配路径：按名比较，禁止位置索引。"""

from __future__ import annotations

import inspect
import re

import numpy as np
import pytest

from egasp.compiled import compile_tp5_mixture
from egasp.core import EGASP
from egasp.data import _egw_tp5, runtime_adapter
from egasp.data.runtime_adapter import TP5Runtime


def test_fb_props_uses_tp5_phase_and_mass_conversion():
    runtime = TP5Runtime()
    egasp = EGASP()
    mass, volume, freezing, boiling = egasp.fb_props(0.5)
    assert abs(mass - runtime.mass_fraction(0.5)) < 1e-12
    assert volume == 0.5
    assert freezing == runtime.phase_limits(0.5)[0]
    assert boiling == runtime.phase_limits(0.5)[1]

    mass, volume, _, _ = egasp.fb_props(mass, query_type="mass")
    assert abs(volume - 0.5) < 1e-12


def test_compiled_mass_fraction_matches_tp5():
    runtime = TP5Runtime()
    assert abs(runtime.mass_fraction(0.5) - 0.5272704841435676) < 1e-12
    assert abs(runtime.volume_fraction(0.5272704841435676) - 0.5) < 1e-12


def test_no_mu_cp_swap_at_overlap():
    new = compile_tp5_mixture(0.5)
    new_by_name = dict(zip(new.property_names, new.evaluate(25.0), strict=False))
    assert new_by_name["mu"] < 0.01  # Pa·s，绝不是 cp ~3.3e3
    assert new_by_name["cp"] > 3000
    assert new_by_name["rho"] > 1000


def test_tp5_mixture_property_names_and_pure_water():
    mixture = compile_tp5_mixture(0.0)
    assert mixture.property_names == ("rho", "mu", "cp", "k", "h", "s")
    at1 = dict(zip(mixture.property_names, mixture.evaluate(1.0), strict=False))
    assert all(np.isfinite(value) for value in at1.values())
    assert mixture.s(25.0) == pytest.approx(TP5Runtime().at(0.0, 25.0)["s"])


def test_tp5_arbitrary_concentration_and_pure_water():
    egasp = EGASP()
    rho = egasp.prop(1.0, 0.0, "rho")
    assert abs(rho - 999.3518) < 0.01
    assert egasp.fb_props(0.0)[2:] == (0.0, 100.0)
    mid = egasp.prop(25.0, 0.33, "rho")
    assert 1000 < mid < 1100
    assert egasp.fb_props(0.33)[2] < 0.0


def test_default_entry_uses_tp5_only():
    egasp = EGASP()
    assert abs(egasp.prop(25.0, 0.5, "mu") - 0.0034544592237238047) < 1e-12
    result = egasp.props(25.0, "volume", 0.5)
    assert abs(result[4] - 1064.7333959645464) < 1e-9
    assert abs(result[7] - 0.0034544592237238047) < 1e-12


def test_no_hardcoded_tp5_property_indices():
    source = inspect.getsource(runtime_adapter)
    assert not re.search(r"values\s*\[[^\]]*,\s*[0-4]\s*,", source), "adapter must not index property axis by number"
    assert "PROPERTY_NAMES" in source
    assert "evaluate_all_many" in source
    assert TP5Runtime._MODEL_MODULE is _egw_tp5
    assert TP5Runtime._LABEL == "EGW-TP5 0.1.16"
