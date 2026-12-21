"""表格桥接 ABI 状态码与 VBA 映射契约回归。"""

from __future__ import annotations

from pathlib import Path

import pytest

from egasp._abi_contract import ABI_VERSION_CODE, BasisCode, BridgeStatus, TemperatureUnitCode
from egasp.spreadsheet_bridge import evaluate_property

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ((1, 1, 0.5, 25.0, 1), BridgeStatus.SUCCESS),
        ((99, 1, 0.5, 25.0, 1), BridgeStatus.INVALID_ARGUMENT),
        ((0, 1, 0.5, 25.0, 1), BridgeStatus.INVALID_ARGUMENT),
        ((11, 1, 0.5, 25.0, 1), BridgeStatus.INVALID_ARGUMENT),
        ((1, 9, 0.5, 25.0, 1), BridgeStatus.INVALID_ARGUMENT),
        ((1, 1, 0.5, 200.0, 1), BridgeStatus.OUT_OF_RANGE),
        ((1, 1, 0.0, 101.0, 1), BridgeStatus.NOT_AVAILABLE),
    ],
)
def test_status_codes(args, expected) -> None:
    status, value = evaluate_property(*args)
    assert status == expected
    if expected is BridgeStatus.SUCCESS:
        assert value is not None
    else:
        assert value is None


def test_abi_constants_are_stable() -> None:
    assert tuple(item.value for item in BridgeStatus) == (1, 2, 3, 4, 5)
    assert tuple(item.value for item in BasisCode) == (1, 2)
    assert tuple(item.value for item in TemperatureUnitCode) == (1, 2)
    assert ABI_VERSION_CODE == 101


def test_all_ten_property_ids_are_routable() -> None:
    expected = {
        1: 1064.7333959645473,
        2: 3368.830673953861,
        3: 0.3846166045226447,
        4: 0.003454459223723811,
        5: -187512.95765073202,
        6: -289.31945874135585,
    }
    for prop, target in expected.items():
        status, value = evaluate_property(prop, 1, 0.5, 25.0, 1)
        assert status is BridgeStatus.SUCCESS
        assert value == pytest.approx(target, rel=1e-12)
    assert evaluate_property(7, 1, 0.5, 25.0, 1)[0] is BridgeStatus.SUCCESS
    assert evaluate_property(8, 1, 0.5, 25.0, 1)[0] is BridgeStatus.SUCCESS
    assert evaluate_property(9, 1, 0.5, 25.0, 1) == (BridgeStatus.SUCCESS, pytest.approx(0.5))
    assert evaluate_property(10, 1, 0.5, 25.0, 1) == (BridgeStatus.SUCCESS, pytest.approx(0.5272704841435676))


def test_vba_maps_not_available_to_xl_err_na() -> None:
    native = (ROOT / "addin" / "EGASP_Native.bas").read_text(encoding="ascii")
    assert "Case EGASP_STATUS_OUT_OF_RANGE: EGASP = CVErr(xlErrNum)" in native
    assert "Case EGASP_STATUS_NOT_AVAILABLE: EGASP = CVErr(xlErrNA)" in native
    assert "Case Else: GoTo Failed" in native
