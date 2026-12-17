"""数据包自校验：manifest 版本、文件 hash、包布局与内嵌模型一致性。"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from egasp.data import _egw_sr1, _egw_tp5
from egasp.data.egw_sr1 import SR1Runtime
from egasp.data.egw_tp5 import TP5Runtime

DATA = Path(__file__).resolve().parents[2] / "src" / "egasp" / "data"

CASES = (
    ("egw-tp5", "0.1.15", _egw_tp5, TP5Runtime),
    ("egw-sr1", "0.1.4", _egw_sr1, SR1Runtime),
)


def _load_evaluator(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("package_name", "version", "module", "runtime_cls"),
    CASES,
    ids=lambda value: value if isinstance(value, str) else None,
)
def test_manifest_files_and_sha256sums(package_name: str, version: str, module, runtime_cls) -> None:
    root = DATA / package_name
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    schema = json.loads((root / "schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(manifest)
    assert manifest["schema"] == "property_dataset.manifest/4"
    assert manifest["version"] == version
    assert manifest["dataset"]["version"] == version
    assert manifest["dataset"]["id"] == package_name.replace("-", ".", 1)
    assert "distribution" not in manifest
    assert "derived_npz" not in manifest["entrypoints"]
    assert set(manifest["entrypoints"]) == {"model", "evaluator", "metrics"}
    assert "aliases" not in manifest

    for rel, expected in manifest["files"].items():
        data = (root / rel).read_bytes()
        assert len(data) == expected["bytes"], rel
        assert hashlib.sha256(data).hexdigest().upper() == expected["sha256"], rel

    sums = {}
    for line in (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, rel = line.split(maxsplit=1)
        sums[rel.strip()] = digest.upper()
    for rel, digest in sums.items():
        assert hashlib.sha256((root / rel).read_bytes()).hexdigest().upper() == digest, rel
    assert "manifest.json" in sums

    archived_model = json.loads((root / "equation" / "model.json").read_text(encoding="utf-8"))
    assert manifest["model_contract"]["schema"] == "coefficient_model/1"
    if package_name == "egw-sr1":
        assert archived_model["model_type"] == "coefficient"
    assert archived_model == module._load_embedded()  # noqa: SLF001
    assert manifest["version"] in runtime_cls._LABEL


@pytest.mark.parametrize(
    ("package_name", "version", "module", "runtime_cls"),
    CASES,
    ids=lambda value: value if isinstance(value, str) else None,
)
def test_package_is_coefficient_only_and_uses_lf(package_name: str, version: str, module, runtime_cls) -> None:
    root = DATA / package_name
    del version, module, runtime_cls
    assert not (root / "tables").exists()
    assert not list(root.rglob("*.npz"))
    assert not any("derived" in p.name for p in root.rglob("*"))
    expected = {
        "README.md",
        "manifest.json",
        "schema.json",
        "SHA256SUMS",
        "equation/model.json",
        "equation/evaluate.py",
        "equation/metrics.json",
    }
    assert {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()} == expected
    for path in root.rglob("*"):
        if path.is_file() and path.suffix.lower() in {
            ".json",
            ".md",
            ".py",
            ".txt",
            ".csv",
            "",
        }:
            assert b"\r\n" not in path.read_bytes(), path.relative_to(root).as_posix()


@pytest.mark.parametrize(
    ("package_name", "version", "module", "runtime_cls"),
    CASES,
    ids=lambda value: value if isinstance(value, str) else None,
)
def test_archived_evaluator_matches_embedded_model(package_name: str, version: str, module, runtime_cls) -> None:
    root = DATA / package_name
    ev = _load_evaluator(root / "equation" / "evaluate.py", f"archived_{package_name}")
    runtime = runtime_cls()
    for vol in (10.0, 50.0, 90.0):
        w = runtime.mass_fraction(vol)
        point = runtime.at(vol, 25.0)
        for prop in runtime.property_names:
            archived = ev.evaluate_checked(prop, w, 25.0)
            embedded = module.evaluate(prop, w, 25.0)
            assert archived == pytest.approx(embedded, rel=1e-8, abs=1e-7)
            assert archived == pytest.approx(point[prop], rel=1e-8, abs=1e-7)
