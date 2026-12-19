"""对正式发布的产物一致性门槛做离线演练。"""

import io
import json
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

spec = spec_from_file_location("release_manifest", Path(__file__).resolve().parents[2] / "tools/release/manifest.py")
manifest = module_from_spec(spec)
spec.loader.exec_module(manifest)

IDENTITY = {"schema": 2, "version": "0.3.4", "commit": "a" * 40}


@pytest.fixture
def staged(tmp_path):
    directory = tmp_path / "assets"
    directory.mkdir()
    records = tmp_path / "records"
    version = IDENTITY["version"]
    for name in manifest.base_names(version):
        (directory / name).write_text(name, encoding="ascii")
    installer = directory / manifest.installer_name(version)
    installer.write_bytes(b"exact installer bytes")
    manifest.make_candidate(directory, records, IDENTITY)
    profiles = {
        name: {
            "hosts": dict.fromkeys(hosts, "x64 12.34.56"),
            "checks": dict.fromkeys(manifest.CHECKS | {"rollback", "roundtrip"}, True),
        }
        for name, hosts in manifest.PROFILES.items()
    }
    report = {**IDENTITY, "installer_sha256": manifest.digest(installer), "profiles": profiles}
    manifest.write_json(records / "office-acceptance.json", report)
    return directory, records, installer, report


def test_release_accepts_complete_candidate(staged):
    directory, records, installer, _ = staged
    files = manifest.verify_release(directory, records, IDENTITY)
    assert set(files) == {
        "egasp-0.3.4-py3-none-any.whl",
        "egasp-0.3.4.tar.gz",
        "egasp-0.3.4-windows-x64.exe",
    }
    assert files[installer.name] == manifest.digest(installer)


def test_release_rejects_wrong_tag(staged, monkeypatch, capsys):
    directory, records, _, _ = staged
    monkeypatch.setattr(manifest, "identity", lambda: IDENTITY)
    monkeypatch.setattr(
        manifest.sys,
        "argv",
        [
            "manifest.py",
            "verify",
            str(directory),
            "--records",
            str(records),
            "--tag",
            "v0.9.9",
        ],
    )
    assert manifest.main() == 1
    assert "Git tag 与源码版本不一致" in capsys.readouterr().err


@pytest.mark.parametrize("mutation", ["missing", "tampered", "unverified", "commit", "installer-hash", "old-7z"])
def test_release_rejects_incomplete_or_mismatched_candidate(staged, mutation):
    directory, records, installer, report = staged
    if mutation == "missing":
        installer.unlink()
    elif mutation == "tampered":
        installer.write_bytes(b"changed")
    elif mutation == "unverified":
        report["profiles"]["wps-only"]["checks"]["restart"] = False
    elif mutation == "commit":
        report["commit"] = "b" * 40
    elif mutation == "installer-hash":
        report["installer_sha256"] = "c" * 64
    elif mutation == "old-7z":
        (directory / "egasp-v0.3.4.7z").write_bytes(b"old package")
    manifest.write_json(records / "office-acceptance.json", report)
    with pytest.raises((ValueError, FileNotFoundError)):
        manifest.verify_release(directory, records, IDENTITY)


def test_asset_hash_error_lists_missing_and_extra(tmp_path):
    directory = tmp_path / "assets"
    directory.mkdir()
    (directory / "extra.bin").write_bytes(b"x")
    with pytest.raises(ValueError) as exc_info:
        manifest.asset_hashes(directory, "0.3.4")
    message = str(exc_info.value)
    assert "缺失" in message
    assert "多余" in message
    assert "extra.bin" in message
    assert "egasp-0.3.4.tar.gz" in message


def test_pypi_retry_only_uploads_missing_files(staged, monkeypatch):
    directory, _, _, _ = staged
    wheel = directory / "egasp-0.3.4-py3-none-any.whl"
    data = {"urls": [{"filename": wheel.name, "digests": {"sha256": manifest.digest(wheel)}}]}
    monkeypatch.setattr(manifest, "urlopen", lambda *_, **__: io.StringIO(json.dumps(data)))
    pending = directory / "pending"
    manifest.check_pypi(directory, "0.3.4", pending)
    assert [path.name for path in pending.iterdir()] == ["egasp-0.3.4.tar.gz"]
    wheel.write_bytes(b"mismatched build")
    with pytest.raises(ValueError, match="PyPI"):
        manifest.check_pypi(directory, "0.3.4", pending)
