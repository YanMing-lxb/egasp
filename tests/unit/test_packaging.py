"""打包护栏：pyproject.toml 的两套 dev 依赖声明必须一致，并锁定 3.15 基线。

背景：``[project.optional-dependencies].dev``（PEP 621 extras，给 pip 用户）与
``[dependency-groups].dev``（PEP 735，给 uv 开发者）无法互相 include，一旦只改
其中一处就会悄悄分叉。这里用解析出的 TOML 直接比对两边，作为迁移与后续
维护的护栏。
"""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest
from packaging.version import Version

PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"


@pytest.fixture(scope="module")
def pyproject() -> dict:
    with PYPROJECT.open("rb") as f:
        return tomllib.load(f)


def _lower_bounds(requirements: list[str]) -> dict[str, str | None]:
    """把 ``name>=1.2.3`` 归一化成 ``{小写名: 下限}``，无下限则为 ``None``。"""
    bounds: dict[str, str | None] = {}
    for requirement in requirements:
        name, sep, version = requirement.partition(">=")
        bounds[name.strip().lower()] = version.strip() if sep else None
    return bounds


def test_requires_python_covers_315(pyproject: dict) -> None:
    assert pyproject["project"]["requires-python"] == ">=3.15"


def test_both_dev_tables_exist_and_match(pyproject: dict) -> None:
    extras = pyproject["project"]["optional-dependencies"]["dev"]
    group = pyproject["dependency-groups"]["dev"]
    assert _lower_bounds(extras) == _lower_bounds(group)


def test_dev_lower_bounds_are_pinned(pyproject: dict) -> None:
    """每个 dev 依赖都必须带下限：上限/浮动版本会让 CI 每次装到不同版本。"""
    for table in (
        pyproject["project"]["optional-dependencies"]["dev"],
        pyproject["dependency-groups"]["dev"],
    ):
        for requirement in table:
            assert ">=" in requirement, f"缺少版本下限: {requirement}"


def test_runtime_dependencies_carry_lower_bounds(pyproject: dict) -> None:
    for requirement in pyproject["project"]["dependencies"]:
        assert ">=" in requirement, f"运行时依赖缺少版本下限: {requirement}"


def test_runtime_deps_no_third_party_toml(pyproject: dict) -> None:
    """``toml`` 已由标准库 ``tomllib``/``json`` 替代，不得回到运行时依赖。"""
    bounds = _lower_bounds(pyproject["project"]["dependencies"])
    assert "toml" not in bounds


def test_pep639_license_and_no_license_classifier(pyproject: dict) -> None:
    """setuptools 对 PEP 639 有硬性要求：用 license 表达式时不得再有 License 分类器。"""
    project = pyproject["project"]
    assert project["license"] == "GPL-3.0-or-later"
    assert not [c for c in project.get("classifiers", []) if c.startswith("License ::")]


def test_ruff_and_pytest_target_315(pyproject: dict) -> None:
    tool = pyproject["tool"]
    assert tool["ruff"]["target-version"] == "py315"
    minversion = Version(tool["pytest"]["ini_options"]["minversion"])
    assert minversion >= Version("9.1")
