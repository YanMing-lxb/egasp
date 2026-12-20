"""EGASP 内核：浓度往返边界吸附与 props 回归基准。"""

from __future__ import annotations

import numpy as np
import pytest

import egasp.core as core
from egasp.core import EGASP
from egasp.exceptions import InvalidInputError, PropertyOutOfRangeError


class _StubRuntime:
    """stub：体积/质量换算与相界均可注入受控返回值。"""

    def __init__(self, volume: float, mass: float = 0.0) -> None:
        self._volume = volume
        self._mass = mass

    def mass_fraction(self, volume_fraction: float) -> float:
        return self._mass

    def volume_fraction(self, mass: float) -> float:
        return self._volume

    def phase_limits(self, volume_fraction: float) -> tuple[float, float]:
        return float("nan"), float("nan")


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
    mass, volume, freezing, boiling, rho, cp, k, mu, h, s = eg.props(25.0, "volume", 0.5)
    assert mass == pytest.approx(0.5272704841435676)
    assert volume == pytest.approx(0.5)
    assert freezing == pytest.approx(-37.491)
    assert boiling == pytest.approx(107.636)
    assert rho == pytest.approx(1064.7333959645464)
    assert cp == pytest.approx(3368.830673953867)
    assert k == pytest.approx(0.3846166045226446)
    assert mu == pytest.approx(0.0034544592237238047)
    # 总表 h 为 T0=25 °C 离线绝对基准 h0（非零，随浓度变化）+ 显热 + 离线校正；回归锁定值（非独立物理验证）。
    assert h == pytest.approx(-187512.95765073207)
    # 总表 s 为 T0=25 °C 离线绝对基准 s0（非零，随浓度变化）+ 显热/熵积分；回归锁定值（非独立物理验证）。
    assert s == pytest.approx(-289.31945874135545)


def test_fb_props_mass_non_finite_volume_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """mass 分支换算出 NaN 体积分数时，应在吸附前收口为 InvalidInputError。"""
    monkeypatch.setattr(core, "get_runtime", lambda dataset: _StubRuntime(float("nan")))
    eg = EGASP()
    with pytest.raises(InvalidInputError):
        eg.fb_props(0.5, "mass")


def test_fb_props_mass_out_of_range_volume_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """mass 分支换算出越界体积分数时，应抛 PropertyOutOfRangeError。"""
    # volume_fraction 返回 0–1 体积分数；1.5 超出 [0, 1]。
    monkeypatch.setattr(core, "get_runtime", lambda dataset: _StubRuntime(1.5))
    eg = EGASP()
    with pytest.raises(PropertyOutOfRangeError):
        eg.fb_props(0.5, "mass")


def test_props_boundary_is_validated_without_rounding() -> None:
    """边界校验使用未舍入的摄氏温度，超出 1e-6 也必须拒绝。"""
    eg = EGASP()
    with pytest.raises(PropertyOutOfRangeError):
        eg.props(125.0000004)
    with pytest.raises(PropertyOutOfRangeError):
        eg.props(-50.0000004)
    with pytest.raises(PropertyOutOfRangeError):
        eg.props(398.1500004, temp_unit="K")
    # 边界内与恰好边界仍接受
    assert eg.props(125.0)[4] is not None
    assert eg.props(-50.0)[4] is not None


@pytest.mark.parametrize(
    "bad",
    ["25", True, [True], np.array(["25", "30"]), np.array([True, False]), 25 + 1j],
)
def test_prop_rejects_non_real_temperature_inputs(bad: object) -> None:
    """字符串、布尔、复数等非实数温度（标量或数组）一律 InvalidInputError。"""
    eg = EGASP()
    with pytest.raises(InvalidInputError):
        eg.prop(bad, 0.5, "rho")


def test_prop_accepts_numeric_lists() -> None:
    eg = EGASP()
    values = eg.prop([0, 25, 50], 0.5, "rho")
    assert isinstance(values, np.ndarray)
    assert values.shape == (3,)
    assert np.isfinite(values).all()


@pytest.mark.parametrize("bad_unit", [None, 273, ["K"], True])
def test_temp_unit_non_string_raises_invalid_input(bad_unit: object) -> None:
    eg = EGASP()
    with pytest.raises(InvalidInputError):
        eg.props(25, temp_unit=bad_unit)  # type: ignore[arg-type]
    with pytest.raises(InvalidInputError):
        eg.fb_props(0.5, temp_unit=bad_unit)  # type: ignore[arg-type]
