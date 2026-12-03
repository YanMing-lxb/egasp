# /// script
# requires-python = ">=3.15"
# dependencies = ["cffi>=2.1.1", "setuptools>=84.2.1"]
# ///
"""构建并验证 Windows x64 表格桥接 DLL 及私有运行时。"""

import argparse
import hashlib
import importlib.metadata
import json
import runpy
import shutil
import struct
import subprocess
import sys
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

from cffi import FFI

ROOT = Path(__file__).resolve().parents[2]
RUNTIME_NAME = "python-3.15.2-embed-amd64.zip"
RUNTIME_URL = f"https://www.python.org/ftp/python/3.15.2/{RUNTIME_NAME}"
RUNTIME_SHA256 = "d012f3aa29cf07436dae8aea1fec0fd195c2612a0b059b1f915ae0afb9ad1f62"
API = """
int32_t egasp_abi_version(void);
int32_t egasp_eval(int32_t prop, int32_t conc_type, double fraction, double temp_c,
                  double *out_value);
"""
INIT = """
from _egasp_bridge import ffi
from egasp.spreadsheet_bridge import ABI_VERSION, INTERNAL_ERROR, INVALID_ARGUMENT, SUCCESS, evaluate_property

@ffi.def_extern()
def egasp_abi_version():
    return ABI_VERSION

@ffi.def_extern(error=INTERNAL_ERROR)
def egasp_eval(prop, conc_type, fraction, temp_c, out_value):
    if out_value == ffi.NULL:
        return INVALID_ARGUMENT
    status, value = evaluate_property(prop, conc_type, fraction, temp_c)
    if status == SUCCESS:
        out_value[0] = value
    return status
"""


def create_builder() -> FFI:
    builder = FFI()
    builder.embedding_api(API)
    builder.set_source("_egasp_bridge", "#include <stdint.h>")
    builder.embedding_init_code(INIT)
    return builder


def copy_distribution(distribution: importlib.metadata.Distribution, destination: Path) -> None:
    if distribution.files is None:
        raise ValueError(f"{distribution.metadata['Name']} 缺少文件清单")
    for entry in distribution.files:
        relative = Path(entry)
        if ".." in relative.parts or relative.suffix == ".pyc":
            continue
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(distribution.locate_file(entry), target)


def validate_runtime_archive(archive: Path) -> None:
    with archive.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != RUNTIME_SHA256:
            raise ValueError(f"CPython 嵌入发行版 SHA-256 与锁定值不符：{archive}")


def default_runtime_archive(*, offline: bool) -> Path:
    archive = ROOT / "downloads" / RUNTIME_NAME
    if archive.is_file():
        return archive
    if offline:
        raise FileNotFoundError(f"离线构建缺少 {archive}，可用 ARCHIVE=... 指定本地 ZIP")

    archive.parent.mkdir(parents=True, exist_ok=True)
    print(f"正在下载 {RUNTIME_NAME}...", flush=True)
    with TemporaryDirectory(dir=archive.parent, prefix="cpython-") as folder:
        downloaded = Path(folder) / RUNTIME_NAME
        with urlopen(RUNTIME_URL, timeout=30) as source, downloaded.open("wb") as target:
            shutil.copyfileobj(source, target)
        validate_runtime_archive(downloaded)
        downloaded.replace(archive)
    return archive


def stage_runtime(archive: Path, runtime_site: Path, output: Path) -> None:
    validate_runtime_archive(archive)
    with ZipFile(archive) as zf:
        zf.getinfo("python315.dll")
        zf.getinfo("python315.zip")
        zf.extractall(output)
    packages = output / "packages"
    packages.mkdir()
    (output / "python315._pth").write_text("python315.zip\n.\npackages\n", encoding="ascii")
    shutil.copytree(ROOT / "src/egasp", packages / "egasp", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(ROOT / "LICENSE", output / "EGASP-LICENSE.txt")
    copy_distribution(importlib.metadata.distribution("cffi"), packages)
    lock = subprocess.check_output(
        ["uv", "export", "--offline", "--locked", "--no-dev", "--no-emit-project", "--format", "pylock.toml"],
        cwd=ROOT,
        encoding="utf-8",
    )
    for entry in tomllib.loads(lock)["packages"]:
        name = entry["name"]
        distributions = importlib.metadata.distributions(name=name, path=[str(runtime_site)])
        distribution = next((item for item in distributions if item.version == entry["version"]), None)
        if distribution is not None:
            copy_distribution(distribution, packages)
        elif "marker" not in entry:
            raise ValueError(f"{runtime_site} 缺少锁定依赖 {name}=={entry['version']}")


def build_cli(compiler: str, output: Path) -> None:
    work = output / "build"
    icon = (ROOT / "src/egasp/data/egasp.ico").as_posix()
    (work / "egasp_cli.rc").write_text(f'1 ICON "{icon}"\n', encoding="utf-8-sig")
    subprocess.run(["rc.exe", "/nologo", "/fo", "egasp_cli.res", "egasp_cli.rc"], cwd=work, check=True)
    python = Path(sys.base_prefix)
    executable = output / "egasp.exe"
    subprocess.run(
        [
            compiler, "/nologo", "/W4", f"/I{python / 'include'}", f"/Fe:{executable}",
            str(Path(__file__).with_name("egasp_cli.c")), "egasp_cli.res",
            "/link", f"/LIBPATH:{python / 'libs'}", "python315.lib",
        ],
        cwd=work,
        check=True,
    )
    version = subprocess.check_output([str(executable), "--version"], cwd=work, text=True, timeout=30)
    result = subprocess.check_output([str(executable), "--format", "json", "25"], cwd=work, timeout=30)
    expected = runpy.run_path(str(ROOT / "src/egasp/version.py"))["__version__"]
    if not json.loads(result) or version.strip().split()[-1] != expected:
        raise RuntimeError("CLI 打包后的版本或 JSON 查询未通过")


def verify_failures(probe: Path, output: Path) -> None:
    """在隔离副本上检查缺文件行为，保留完整构建产物。"""
    with TemporaryDirectory(dir=output.parent, prefix="EGASP 隔离验证 ") as folder:
        bundle = Path(folder) / "私有运行时"
        shutil.copytree(output, bundle, ignore=shutil.ignore_patterns("build", "__pycache__"))
        command = [str(probe), str(bundle / "egasp_bridge.dll")]
        subprocess.run(command, cwd=folder, check=True, timeout=30)
        failures = {"egasp_bridge.dll": 2, "python315.dll": 2, "packages/numpy": 3}
        for relative, expected in failures.items():
            path = bundle / relative
            disabled = path.with_name(f"{path.name}.disabled")
            path.rename(disabled)
            try:
                result = subprocess.run(command, cwd=folder, capture_output=True, timeout=30, check=False)
                if result.returncode != expected:
                    raise RuntimeError(f"缺少 {relative}：预期退出码 {expected}，实际为 {result.returncode}")
            finally:
                disabled.rename(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--emit-c", action="store_true", help="仅生成 CFFI C 源码")
    parser.add_argument("--runtime-archive", type=Path)
    parser.add_argument("--offline", action="store_true", help="仅使用本地 CPython 嵌入包")
    parser.add_argument("--runtime-site", type=Path, default=ROOT / ".venv/Lib/site-packages")
    args = parser.parse_args()
    output = args.output.resolve()
    builder = create_builder()
    if args.emit_c:
        output.mkdir(parents=True, exist_ok=True)
        builder.emit_c_code(str(output / "egasp_bridge.c"))
        return
    if sys.platform != "win32" or struct.calcsize("P") != 8 or sys.version_info[:3] != (3, 15, 2):
        parser.error("需要 Windows x64 CPython 3.15.2")
    compiler = shutil.which("cl.exe")
    if compiler is None:
        parser.error("需要 MSVC x64 开发者命令行")
    if output.exists() and any(output.iterdir()):
        parser.error("请指定空的输出目录")

    try:
        archive = args.runtime_archive or default_runtime_archive(offline=args.offline)
        output.mkdir(parents=True, exist_ok=True)
        stage_runtime(archive, args.runtime_site, output)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"准备私有运行时失败：{exc}\n")
    builder.compile(tmpdir=str(output / "build"), target=str(output / "egasp_bridge.dll"), verbose=True)
    build_cli(compiler, output)
    probe = output / "build/egasp_probe.exe"
    subprocess.run(
        [compiler, "/nologo", "/W4", f"/Fe:{probe}", str(Path(__file__).with_name("spreadsheet_probe.c"))],
        cwd=probe.parent,
        check=True,
    )
    subprocess.run([str(probe), str(output / "egasp_bridge.dll")], check=True, timeout=30)
    verify_failures(probe, output)


if __name__ == "__main__":
    main()
