"""生成候选清单并校验同版本晋升的文件。"""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
PROFILES = {"excel-only": {"excel"}, "wps-only": {"wps"}, "both": {"excel", "wps"}}
CHECKS = {
    "download",
    "install",
    "restart",
    "formula",
    "cli",
    "upgrade",
    "uninstall",
    "reinstall",
    "other_addins",
}


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def identity() -> dict:
    source = (ROOT / "src/egasp/version.py").read_text(encoding="utf-8")
    version = re.search(r'^__version__ = "(\d+\.\d+\.\d+)"$', source, re.MULTILINE)
    if version is None:
        raise ValueError("无法读取 EGASP 版本")
    head = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True, errors="replace").strip()
    return {"schema": 2, "version": version[1], "commit": head}


def base_names(version: str) -> set[str]:
    return {
        f"egasp-{version}-py3-none-any.whl",
        f"egasp-{version}.tar.gz",
    }


def installer_name(version: str) -> str:
    return f"egasp-{version}-windows-x64.exe"


def release_names(version: str) -> set[str]:
    return base_names(version) | {installer_name(version)}


def check_identity(report: dict, expected: dict) -> None:
    if any(report.get(key) != value for key, value in expected.items()):
        raise ValueError("候选记录的版本或提交与检出版本不一致")


def asset_hashes(directory: Path, version: str) -> dict[str, str]:
    names = release_names(version)
    actual = {path.name for path in directory.iterdir()}
    missing = sorted(names - actual)
    extra = sorted(actual - names)
    if missing or extra:
        detail = []
        if missing:
            detail.append(f"缺失: {', '.join(missing)}")
        if extra:
            detail.append(f"多余: {', '.join(extra)}")
        raise ValueError("发布资产与清单不符（应为同版本 sdist、wheel 和 Windows 安装器）：" + "；".join(detail))
    return {name: digest(directory / name) for name in sorted(names)}


def make_candidate(directory: Path, records: Path, expected: dict) -> None:
    files = asset_hashes(directory, expected["version"])
    records.mkdir(parents=True, exist_ok=True)
    write_json(records / "candidate.json", {**expected, "files": files})
    checksums = "".join(f"{value}  {name}\n" for name, value in files.items())
    (records / "SHA256SUMS").write_text(checksums, encoding="ascii", newline="\n")


def verify_candidate(directory: Path, records: Path, expected: dict) -> dict[str, str]:
    candidate = read_json(records / "candidate.json")
    check_identity(candidate, expected)
    files = candidate["files"]
    actual = asset_hashes(directory, expected["version"])
    if set(files) != actual.keys():
        raise ValueError("候选资产清单不完整")
    for name, value in actual.items():
        if files[name] != value:
            raise ValueError(f"SHA-256 不匹配：{name}")
    return actual


def verify_release(directory: Path, records: Path, expected: dict) -> dict[str, str]:
    version = expected["version"]
    files = verify_candidate(directory, records, expected)
    report = read_json(records / "office-acceptance.json")
    check_identity(report, expected)
    if report.get("installer_sha256") != files[installer_name(version)]:
        raise ValueError("Office 验收使用了不同的安装器")
    profiles = report["profiles"]
    if set(profiles) != PROFILES.keys():
        raise ValueError("需要 Excel 单装、WPS 单装和双宿主验收")
    for name, required_hosts in PROFILES.items():
        result = profiles[name]
        hosts = result["hosts"]
        if set(hosts) != required_hosts or any(not isinstance(v, str) or not v.strip() for v in hosts.values()):
            raise ValueError(f"{name} 缺少宿主具体版本")
        checks = CHECKS | ({"rollback", "roundtrip"} if name == "both" else set())
        if any(result["checks"].get(check) is not True for check in checks):
            raise ValueError(f"{name} 验收未全部通过")
    return files


def check_pypi(directory: Path, version: str, upload: Path) -> None:
    published = {}
    try:
        with urlopen(f"https://pypi.org/pypi/egasp/{version}/json", timeout=30) as response:
            published = {item["filename"]: item["digests"]["sha256"] for item in json.load(response)["urls"]}
    except HTTPError as exc:
        if exc.code != 404:
            raise
    for name in sorted(base_names(version)):
        source = directory / name
        if name in published:
            if published[name] != digest(source):
                raise ValueError(f"PyPI 已发布的 {name} 与候选字节不一致")
        else:
            upload.mkdir(parents=True, exist_ok=True)
            (upload / name).write_bytes(source.read_bytes())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["candidate", "verify-candidate", "office-template", "verify", "pypi"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--records", required=True, type=Path)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--upload", type=Path)
    args = parser.parse_args()
    try:
        expected = identity()
        if args.tag != f"v{expected['version']}":
            raise ValueError("Git tag 与源码版本不一致")
        if args.mode == "candidate":
            make_candidate(args.directory, args.records, expected)
        elif args.mode == "verify-candidate":
            verify_candidate(args.directory, args.records, expected)
        elif args.mode == "office-template":
            files = verify_candidate(args.directory, args.records, expected)
            report = args.records / "office-acceptance.json"
            if report.exists():
                raise ValueError("已存在 Office 验收记录")
            profiles = {
                name: {
                    "hosts": dict.fromkeys(sorted(hosts), ""),
                    "checks": dict.fromkeys(
                        sorted(CHECKS | ({"rollback", "roundtrip"} if name == "both" else set())), False
                    ),
                }
                for name, hosts in PROFILES.items()
            }
            write_json(
                report,
                {**expected, "installer_sha256": files[installer_name(expected["version"])], "profiles": profiles},
            )
        else:
            verify_release(args.directory, args.records, expected)
            if args.mode == "pypi":
                if args.upload is None:
                    raise ValueError("pypi 需要指定 --upload")
                check_pypi(args.directory, expected["version"], args.upload)
    except (ValueError, KeyError, OSError, TypeError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
