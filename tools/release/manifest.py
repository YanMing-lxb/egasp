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
    "download", "install", "restart", "formula", "upgrade", "uninstall", "reinstall", "migration", "other_addins",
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
    head = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    return {"schema": 1, "version": version[1], "commit": head}


def base_names(version: str) -> set[str]:
    return {
        f"egasp-{version}-py3-none-any.whl",
        f"egasp-{version}.tar.gz",
        f"egasp-{version}-windows-x64.zip",
        f"egasp-v{version}.7z",
    }


def installer_name(version: str) -> str:
    return f"egasp-spreadsheet-{version}-windows-x64.exe"


def make_candidate(directory: Path, identity_info: dict, native: Path | None) -> None:
    files = {name: digest(directory / name) for name in sorted(base_names(identity_info["version"]))}
    write_json(directory / "candidate.json", {**identity_info, "files": files, "native_sha256": digest(native) if native else None})


def check_identity(report: dict, expected: dict) -> None:
    if any(report.get(key) != value for key, value in expected.items()):
        raise ValueError("候选记录的版本或提交与检出版本不一致")


def verify_release(directory: Path, expected: dict) -> dict[str, str]:
    version = expected["version"]
    candidate = read_json(directory / "candidate.json")
    report = read_json(directory / "office-acceptance.json")
    check_identity(candidate, expected)
    check_identity(report, expected)
    native_hash = candidate.get("native_sha256")
    if not isinstance(native_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", native_hash):
        raise ValueError("缺少原生加载项载荷校验值")
    if report.get("native_sha256") != native_hash:
        raise ValueError("Office 构建使用了不同的 DLL 载荷")
    files = candidate["files"]
    if set(files) != base_names(version):
        raise ValueError("候选资产清单不完整")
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
    installer = installer_name(version)
    files = {**files, installer: report["installer_sha256"]}
    allowed = files.keys() | {"candidate.json", "office-acceptance.json", "SHA256SUMS"}
    if any(path.name not in allowed for path in directory.iterdir()):
        raise ValueError("草稿含有未经校验的额外资产")
    for name, expected_hash in files.items():
        if digest(directory / name) != expected_hash:
            raise ValueError(f"SHA-256 不匹配：{name}")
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
        if not name.endswith((".whl", ".tar.gz")):
            continue
        source = directory / name
        if name in published:
            if published[name] != digest(source):
                raise ValueError(f"PyPI 已发布的 {name} 与候选字节不一致")
        else:
            upload.mkdir(parents=True, exist_ok=True)
            (upload / name).write_bytes(source.read_bytes())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["candidate", "verify-native", "office-template", "verify", "pypi"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--native", type=Path)
    parser.add_argument("--tag")
    parser.add_argument("--upload", type=Path)
    args = parser.parse_args()
    try:
        expected = identity()
        if args.tag is not None and args.tag != f"v{expected['version']}":
            raise ValueError("Git tag 与源码版本不一致")
        if args.mode == "candidate":
            make_candidate(args.directory, expected, args.native)
        elif args.mode in {"verify-native", "office-template"}:
            if subprocess.run(["git", "-C", str(ROOT), "diff", "--quiet", "HEAD", "--"], check=False).returncode:
                raise ValueError("专机验收须检出无未提交修改的候选提交")
            candidate = read_json(args.directory / "candidate.json")
            check_identity(candidate, expected)
            if args.native is None or digest(args.native) != candidate.get("native_sha256"):
                raise ValueError("DLL 载荷 SHA-256 与候选清单不符")
            if args.mode == "office-template":
                report = args.directory / "office-acceptance.json"
                if report.exists():
                    raise ValueError("已存在 Office 验收记录")
                installer_hash = digest(args.directory / installer_name(expected["version"]))
                profiles = {
                    name: {
                        "hosts": dict.fromkeys(sorted(hosts), ""),
                        "checks": dict.fromkeys(sorted(CHECKS | ({"rollback", "roundtrip"} if name == "both" else set())), False),
                    }
                    for name, hosts in PROFILES.items()
                }
                write_json(report, {**expected, "native_sha256": candidate["native_sha256"],
                                    "installer_sha256": installer_hash, "profiles": profiles})
        else:
            files = verify_release(args.directory, expected)
            if args.mode == "verify":
                checksums = "".join(f"{value}  {name}\n" for name, value in sorted(files.items()))
                (args.directory / "SHA256SUMS").write_text(checksums, encoding="ascii", newline="\n")
            elif args.upload is not None:
                check_pypi(args.directory, expected["version"], args.upload)
            else:
                raise ValueError("pypi 需要指定 --upload")
    except (ValueError, KeyError, OSError, TypeError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
