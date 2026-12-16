"""表格桥接 ABI 状态码与 VBA 映射契约回归。"""

from __future__ import annotations

from pathlib import Path

import pytest

from egasp.spreadsheet_bridge import (
    INTERNAL_ERROR,
    INVALID_ARGUMENT,
    NOT_AVAILABLE,
    OUT_OF_RANGE,
    SUCCESS,
    evaluate_property,
)

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ((1, 1, 0.5, 25.0, 1), SUCCESS),
        ((99, 1, 0.5, 25.0, 1), INVALID_ARGUMENT),
        ((1, 9, 0.5, 25.0, 1), INVALID_ARGUMENT),
        ((1, 1, 0.5, 200.0, 1), OUT_OF_RANGE),
        ((1, 1, 0.0, 101.0, 1), NOT_AVAILABLE),
    ],
)
def test_status_codes(args, expected) -> None:
    status, value = evaluate_property(*args)
    assert status == expected
    if expected == SUCCESS:
        assert value is not None
    else:
        assert value is None


def test_abi_constants_are_stable() -> None:
    assert (SUCCESS, INVALID_ARGUMENT, OUT_OF_RANGE, NOT_AVAILABLE, INTERNAL_ERROR) == (1, 2, 3, 4, 5)


def test_vba_maps_not_available_to_xl_err_na() -> None:
    native = (ROOT / "addin" / "EGASP_Native.bas").read_text(encoding="ascii")
    assert "Case 3: EGASP = CVErr(xlErrNum)" in native
    assert "Case 4: EGASP = CVErr(xlErrNA)" in native
    assert "Case Else: GoTo Failed" in native
