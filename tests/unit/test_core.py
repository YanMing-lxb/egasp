"""EGASP 内核：浓度往返边界吸附与 props 回归基准。"""

from __future__ import annotations

import pytest

from egasp.core import EGASP
from egasp.exceptions import PropertyOutOfRangeError


def test_fb_props_volume_endpoints() -> None:
    eg = EGASP()
    mass, volume, freezing, boiling = eg.fb_props(0.0, "volume")
    assert (mass, volume) == pytest.approx((0.0, 0.0))
    mass, volume, _, _ = eg.fb_props(1.0, "volume")
    assert (mass, volume) == pytest.approx((1.0, 1.0))


def test_fb_props_mass_endpoints_snap() -> None:
    """质量分数端点往返体积分数时，端点 ulp 偏差应被容差吸附而非越界。"""
    eg = EGASP()
    mass, volume, _, _ = eg.fb_props(0.0, "mass")
    assert mass == pytest.approx(0.0)
    assert 0.0 <= volume <= 1.0
    mass, volume, _, _ = eg.fb_props(1.0, "mass")
    assert mass == pytest.approx(1.0)
    assert 0.0 <= volume <= 1.0


def test_fb_props_middle_roundtrip_in_range() -> None:
    eg = EGASP()
    mass, volume, _, _ = eg.fb_props(0.5272704841435676, "mass")
    assert 0.0 <= volume <= 1.0
    assert volume == pytest.approx(0.5)


def test_fb_props_out_of_range_mass_raises() -> None:
    eg = EGASP()
    with pytest.raises(PropertyOutOfRangeError):
        eg.fb_props(1.1, "mass")
    with pytest.raises(PropertyOutOfRangeError):
        eg.fb_props(-0.1, "mass")


def test_props_baseline_25c_50vol() -> None:
    """props 一次性返回基准锁定（回归值，非独立物理验证）。"""
    eg = EGASP()
    mass, volume, freezing, boiling, rho, cp, k, mu, h = eg.props(25.0, "volume", 0.5)
    assert mass == pytest.approx(0.5272704841435676)
    assert volume == pytest.approx(0.5)
    assert freezing == pytest.approx(-37.491)
    assert boiling == pytest.approx(107.636)
    assert rho == pytest.approx(1064.7333959645464)
    assert cp == pytest.approx(3368.830673953867)
    assert k == pytest.approx(0.3849307978678482)
    assert mu == pytest.approx(0.0034544592237238047)
    assert h == pytest.approx(82891.89194087601)
