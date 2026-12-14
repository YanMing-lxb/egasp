"""数据包自校验：manifest 版本、文件 hash 与 SHA256SUMS 必须同步。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from jsonschema import Draft202012Validator

from egasp.data.egw_sr1 import SR1Runtime
from egasp.data.egw_tp5 import TP5Runtime

DATA = Path(__file__).resolve().parents[2] / "src" / "egasp" / "data"


@pytest.mark.parametrize(
    ("package_name", "version"),
    [("egw-tp5", "0.1.15"), ("egw-sr1", "0.1.4")],
)
def test_manifest_files_and_sha256sums(package_name: str, version: str) -> None:
    root = DATA / package_name
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    schema = json.loads((root / "schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(manifest)
    assert manifest["version"] == version
    assert manifest["dataset"]["version"] == version
    assert manifest["distribution"] == "private_use_only"
    assert "derived_npz" not in manifest["entrypoints"]
    assert "tables/runtime/derived.npz" not in manifest["aliases"]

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


@pytest.mark.parametrize("package_name", ["egw-tp5", "egw-sr1"])
def test_package_has_no_derived_and_uses_lf(package_name: str) -> None:
    root = DATA / package_name
    assert not any("derived" in p.name for p in root.rglob("*"))
    for path in root.rglob("*"):
        if path.is_file() and path.suffix.lower() in {".json", ".md", ".py", ".txt", ".csv", ""}:
            assert b"\r\n" not in path.read_bytes(), path.relative_to(root).as_posix()


@pytest.mark.parametrize(
    ("runtime_cls", "package_name"),
    [(TP5Runtime, "egw-tp5"), (SR1Runtime, "egw-sr1")],
)
def test_runtime_label_matches_manifest(runtime_cls, package_name: str) -> None:
    manifest = json.loads((DATA / package_name / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["version"] in runtime_cls._LABEL


@pytest.mark.parametrize("package_name", ["egw-tp5", "egw-sr1"])
def test_invalid_cells_are_nan_and_mask_consistent(package_name: str) -> None:
    """相态/物性无效格必须为 NaN；valid 掩码与 quality>=3 必须一致。"""
    root = DATA / package_name
    npz = list((root / "tables" / "runtime").glob("*runtime.npz"))[0]
    with np.load(npz) as d:
        values = d["values"]
        phase = d["phase_status"]
        valid = d["property_valid"]
        quality = d["quality_class"]
        tvalid = d["thermo_valid"]
        tquality = d["thermo_quality_class"]
        entropy = d["s"]

    bad_phase = phase == 1
    # 相态无效格：五物性与熵必须全部为 NaN。
    for k in range(values.shape[1]):
        assert not np.isfinite(values[:, k, :][bad_phase]).any(), (package_name, k)
    assert not np.isfinite(entropy[bad_phase]).any(), package_name

    # 热物性 rho/mu/cp/k：valid=False 格必须 NaN，且与 quality>=3 对齐。
    for k in range(4):
        v = ~valid[:, :, k]
        assert not np.isfinite(values[:, k, :][v]).any(), (package_name, k)
        assert np.array_equal(v, quality[:, :, k] >= 3), (package_name, k)

    # 热焓 h（values 第 5 列）与熵 s：走 thermo_valid / thermo_quality_class 第 1/2 列。
    for k, arr in ((0, values[:, 4, :]), (1, entropy)):
        v = ~tvalid[:, :, k]
        assert not np.isfinite(arr[v]).any(), (package_name, k)
        assert np.array_equal(v, tquality[:, :, k] >= 3), (package_name, k)
