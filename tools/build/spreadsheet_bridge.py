# /// script
# requires-python = ">=3.15"
# dependencies = ["cffi>=2.1.1", "setuptools>=84.2.1"]
# ///
"""构建并验证 Windows x64 表格桥接 DLL 及私有运行时。"""

import argparse
import hashlib
import importlib.metadata
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from cffi import FFI

ROOT = Path(__file__).resolve().parents[2]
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


def stage_runtime(archive: Path, numpy_site: Path, output: Path) -> None:
    with archive.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != RUNTIME_SHA256:
            raise ValueError("CPython 嵌入发行版 SHA-256 与锁定值不符")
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
    numpy = next(importlib.metadata.distributions(name="numpy", path=[str(numpy_site)]), None)
    if numpy is None:
        raise ValueError(f"{numpy_site} 未找到锁定环境的 NumPy")
    copy_distribution(numpy, packages)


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
    parser.add_argument("--numpy-site", type=Path, default=ROOT / ".venv/Lib/site-packages")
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
    if compiler is None or args.runtime_archive is None:
        parser.error("需要 MSVC x64 开发者命令行和 --runtime-archive")
    if output.exists() and any(output.iterdir()):
        parser.error("请指定空的输出目录")

    output.mkdir(parents=True, exist_ok=True)
    stage_runtime(args.runtime_archive, args.numpy_site, output)
    builder.compile(tmpdir=str(output / "build"), target=str(output / "egasp_bridge.dll"), verbose=True)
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
