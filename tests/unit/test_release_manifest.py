"""对正式发布的产物一致性门槛做离线演练。"""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

spec = spec_from_file_location("release_manifest", Path(__file__).resolve().parents[2] / "tools/release/manifest.py")
manifest = module_from_spec(spec)
spec.loader.exec_module(manifest)

IDENTITY = {"schema": 1, "version": "0.3.4", "commit": "a" * 40}


@pytest.fixture
def staged(tmp_path):
    version = IDENTITY["version"]
    for name in manifest.base_names(version):
        (tmp_path / name).write_text(name, encoding="ascii")
    installer = tmp_path / manifest.installer_name(version)
    installer.write_bytes(b"exact installer bytes")
    native = tmp_path / "native.zip"
    native.write_bytes(b"exact runtime bytes")
    manifest.make_candidate(tmp_path, IDENTITY, native)
    profiles = {
        name: {
            "hosts": dict.fromkeys(hosts, "x64 12.34.56"),
            "checks": dict.fromkeys(manifest.CHECKS | {"rollback", "roundtrip"}, True),
        }
        for name, hosts in manifest.PROFILES.items()
    }
    report = {**IDENTITY, "native_sha256": manifest.digest(native), "installer_sha256": manifest.digest(installer),
              "profiles": profiles}
    manifest.write_json(tmp_path / "office-acceptance.json", report)
    native.unlink()
    return tmp_path, installer, report


def test_release_accepts_complete_candidate(staged):
    directory, installer, _ = staged
    assert manifest.verify_release(directory, IDENTITY)[installer.name] == manifest.digest(installer)


@pytest.mark.parametrize("mutation", ["missing", "tampered", "unverified", "commit", "native"])
def test_release_rejects_incomplete_or_mismatched_candidate(staged, mutation):
    directory, installer, report = staged
    if mutation == "missing":
        installer.unlink()
    elif mutation == "tampered":
        installer.write_bytes(b"changed")
    elif mutation == "unverified":
        report["profiles"]["wps-only"]["checks"]["restart"] = False
    elif mutation == "commit":
        report["commit"] = "b" * 40
    else:
        report["native_sha256"] = "c" * 64
    manifest.write_json(directory / "office-acceptance.json", report)
    with pytest.raises((ValueError, FileNotFoundError)):
        manifest.verify_release(directory, IDENTITY)
