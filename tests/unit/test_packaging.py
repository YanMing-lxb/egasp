"""打包护栏：dev 依赖单一声明、下限钉死，并锁定 3.15 基线。

背景：开发与构建期依赖统一写在 ``[dependency-groups].dev``（PEP 735，uv 原生）。
不再双写 ``[project.optional-dependencies].dev``，避免两处漂移导致构建环境缺包。
"""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"
UV_LOCK = Path(__file__).resolve().parents[2] / "uv.lock"


@pytest.fixture(scope="module")
def pyproject() -> dict:
    with PYPROJECT.open("rb") as f:
        return tomllib.load(f)


def _requirements(requirements: list[str]) -> dict[str, Requirement]:
    """解析依赖为 {规范名: Requirement}；重复包名直接失败。"""
    parsed: dict[str, Requirement] = {}
    for raw in requirements:
        requirement = Requirement(raw)
        name = canonicalize_name(requirement.name)
        assert name not in parsed, f"重复依赖声明: {name}"
        parsed[name] = requirement
    return parsed


def _lower_bounds(requirements: list[str]) -> dict[str, str]:
    """把依赖归一化成 ``{小写名: specifier 字符串}``。"""
    return {name: str(requirement.specifier) for name, requirement in _requirements(requirements).items()}


def test_dev_dependencies_have_single_source(pyproject: dict) -> None:
    """dev 依赖只允许存在于 [dependency-groups].dev，不再重复声明为可选依赖。"""
    assert pyproject["dependency-groups"]["dev"]
    assert "dev" not in pyproject["project"].get("optional-dependencies", {})


def test_dev_lower_bounds_are_pinned(pyproject: dict) -> None:
    """每个 dev 依赖都必须带下限：上限/浮动版本会让 CI 每次装到不同版本。"""
    for raw in pyproject["dependency-groups"]["dev"]:
        requirement = Requirement(raw)
        assert any(spec.operator in {">=", "~=", "=="} for spec in requirement.specifier), f"缺少版本下限: {raw}"


def test_runtime_dependencies_carry_lower_bounds(pyproject: dict) -> None:
    for raw in pyproject["project"]["dependencies"]:
        requirement = Requirement(raw)
        assert any(spec.operator in {">=", "~=", "=="} for spec in requirement.specifier), (
            f"运行时依赖缺少版本下限: {raw}"
        )


def test_runtime_deps_no_third_party_toml(pyproject: dict) -> None:
    """``toml`` 已由标准库 ``tomllib``/``json`` 替代，不得回到运行时依赖。"""
    bounds = _lower_bounds(pyproject["project"]["dependencies"])
    assert "toml" not in bounds


def test_numpy_is_optional_array_extra_with_lower_bound(pyproject: dict) -> None:
    """numpy 只服务数组/批量接口，必须是带下限的 ``array`` 可选依赖，不进主依赖。"""
    runtime = _lower_bounds(pyproject["project"]["dependencies"])
    assert "numpy" not in runtime
    extras = pyproject["project"].get("optional-dependencies", {})
    assert "array" in extras
    array_bounds = _lower_bounds(extras["array"])
    assert set(array_bounds) == {"numpy"}
    requirement = _requirements(extras["array"])["numpy"]
    assert any(spec.operator in {">=", "~=", "=="} for spec in requirement.specifier), "array 可选依赖缺少版本下限"


def test_uv_lock_matches_pyproject(pyproject: dict) -> None:
    """uv.lock 中 egasp 的依赖与 specifier 必须与 pyproject 完全一致。"""
    lock = tomllib.loads(UV_LOCK.read_text(encoding="utf-8"))
    entry = next(package for package in lock["package"] if package.get("name") == "egasp")
    metadata = entry["metadata"]
    locked_runtime = {
        canonicalize_name(item["name"]): item.get("specifier", "")
        for item in metadata["requires-dist"]
        if "extra ==" not in item.get("marker", "")
    }
    locked_dev = {
        canonicalize_name(item["name"]): item.get("specifier", "") for item in metadata["requires-dev"]["dev"]
    }
    assert locked_runtime == _lower_bounds(pyproject["project"]["dependencies"])
    assert locked_dev == _lower_bounds(pyproject["dependency-groups"]["dev"])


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
