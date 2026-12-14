"""输入规范化：查询类型与物性 key 对空白/大小写宽容。"""

from __future__ import annotations

import pytest

from egasp.exceptions import InvalidInputError
from egasp.validate import normalize_query_type, validate_prop_key


@pytest.mark.parametrize("raw", ["volume", " V ", "Volume", "V"])
def test_normalize_query_type_volume(raw: str) -> None:
    assert normalize_query_type(raw) == "volume"


@pytest.mark.parametrize("raw", ["mass", " M ", "Mass", "M"])
def test_normalize_query_type_mass(raw: str) -> None:
    assert normalize_query_type(raw) == "mass"


def test_normalize_query_type_empty_uses_default() -> None:
    assert normalize_query_type("   ") == "volume"
    assert normalize_query_type("", "mass") == "mass"


@pytest.mark.parametrize("raw", [" RHO ", "Rho", "rho"])
def test_validate_prop_key_normalizes(raw: str) -> None:
    assert validate_prop_key(raw) == "rho"


def test_invalid_keys_raise() -> None:
    with pytest.raises(InvalidInputError):
        normalize_query_type("concentration")
    with pytest.raises(InvalidInputError):
        validate_prop_key("density")
