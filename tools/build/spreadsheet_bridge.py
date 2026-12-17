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
from zipfile import ZIP_DEFLATED, ZipFile

from cffi import FFI
from packaging.markers import Marker

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.payload import PACKAGE_IGNORE_PATTERNS  # noqa: E402
from shared.python_runtime import (  # noqa: E402
    PYTHON_DLL,
    PYTHON_LIB,
    PYTHON_PTH,
    PYTHON_VERSION,
    PYTHON_XY,
    PYTHON_ZIP,
)

ROOT = Path(__file__).resolve().parents[2]
# 运行时 Python 版本与文件名统一由 .python-version 派生（与 CI、uv 构建环境一致）。
_PYTHON_VERSION_PARTS = tuple(int(part) for part in PYTHON_VERSION.split("."))
_PYTHON_XY = PYTHON_XY
# 表格桥接只做标量数值查询，不需要 rich 的可选高亮/ Markdown 依赖；
# mdurl 只是 markdown-it-py 的传递依赖，跳过 markdown-it-py 后同样无需打包。
_SKIP_DISTRIBUTIONS = {"pygments", "markdown-it-py", "mdurl"}
# 运行时不读取类型桩、C 头文件或 NumPy/F2PY 构建期源码。
_DEV_FILE_SUFFIXES = {".pyc", ".pyi", ".pxd", ".pyx", ".h", ".hpp", ".c", ".cpp"}
# 私有运行时只提供 egasp CLI 与标量桥接，明确排除 NumPy 的自测与未用子模块。
_NUMPY_SKIP_PARTS = {"tests", "testing", "f2py", "typing", "_pyinstaller", "doc", "random", "polynomial", "fft", "ma"}
RUNTIME_NAME = f"python-{PYTHON_VERSION}-embed-amd64.zip"
RUNTIME_URL = f"https://www.python.org/ftp/python/{PYTHON_VERSION}/{RUNTIME_NAME}"
RUNTIME_SHA256 = "d012f3aa29cf07436dae8aea1fec0fd195c2612a0b059b1f915ae0afb9ad1f62"
RUNTIME_BUILD_FILES = {"python.exe", "pythonw.exe", "python3t.dll", "build-details.json"}
# 私有运行时不需要的标准库子目录（调试/测试/网络/数据库等），保留核心解释器、
# encodings、importlib、ctypes、rich 与 NumPy 运行所需模块。
_STDLIB_SKIP_DIRS = frozenset(
    {
        "profiling",
        "pydoc_data",
        "asyncio",
        "_pyrepl",
        "multiprocessing",
        "email",
        "xml",
        "unittest",
        "http",
        "concurrent",
        "xmlrpc",
        "wsgiref",
        "curses",
        "dbm",
        "sqlite3",
        "zoneinfo",
        "__phello__",
        "idlelib",
        "tkinter",
        "turtledemo",
    }
)
_STDLIB_SKIP_MODULES = frozenset(
    {
        "pdb.pyc",
        "bdb.pyc",
        "doctest.pyc",
        "pickletools.pyc",
        "trace.pyc",
        "pstats.pyc",
        "plistlib.pyc",
        "uuid.pyc",
        "socket.pyc",
        "ssl.pyc",
        "webbrowser.pyc",
        "wave.pyc",
        "mailbox.pyc",
        "imaplib.pyc",
        "ftplib.pyc",
        "smtplib.pyc",
        "ipaddress.pyc",
        "statistics.pyc",
        "calendar.pyc",
        "modulefinder.pyc",
        "tracemalloc.pyc",
        "pydoc.pyc",
        "difflib.pyc",
    }
)
RUNTIME_SKIP_FILES = RUNTIME_BUILD_FILES | {
    "_remote_debugging.pyd",
    "_decimal.pyd",
    "_zstd.pyd",
    "pyexpat.pyd",
    "_elementtree.pyd",
    "unicodedata.pyd",
    "sqlite3.dll",
    "_sqlite3.pyd",
    "libcrypto-3.dll",
    "libssl-3.dll",
    "_ssl.pyd",
    "_hashlib.pyd",
    "_asyncio.pyd",
    "_zoneinfo.pyd",
    "_multiprocessing.pyd",
    "_overlapped.pyd",
    "_queue.pyd",
    "_wmi.pyd",
    "_socket.pyd",
    "select.pyd",
    "winsound.pyd",
    "_bz2.pyd",
    "_lzma.pyd",
    "_uuid.pyd",
}
# 私有运行时目标环境（Windows x64 + CPython）的 PEP 508 marker 求值环境。
_TARGET_MARKER_ENV = {
    "implementation_name": "cpython",
    "implementation_version": PYTHON_VERSION,
    "os_name": "nt",
    "platform_machine": "AMD64",
    "platform_python_implementation": "CPython",
    "platform_release": "",
    "platform_system": "Windows",
    "platform_version": "",
    "python_full_version": PYTHON_VERSION,
    "python_version": _PYTHON_XY,
    "sys_platform": "win32",
    "extra": "",
}
API = """
int32_t egasp_abi_version(void);
int32_t egasp_query(int32_t prop, int32_t basis, double fraction, double temperature,
                   int32_t unit, double *out_value);
"""
INIT = """
from _egasp_bridge import ffi
from egasp.spreadsheet_bridge import ABI_VERSION, INTERNAL_ERROR, INVALID_ARGUMENT, SUCCESS, evaluate_property

@ffi.def_extern()
def egasp_abi_version():
    return ABI_VERSION

@ffi.def_extern(error=INTERNAL_ERROR)
def egasp_query(prop, basis, fraction, temperature, unit, out_value):
    if out_value == ffi.NULL:
        return INVALID_ARGUMENT
    status, value = evaluate_property(prop, basis, fraction, temperature, unit)
    if status == SUCCESS:
        out_value[0] = value
    return status
"""


def _step(message: str) -> None:
    print(f"==> {message}", flush=True)


def _ok(message: str) -> None:
    print(f"✓ {message}", flush=True)


def create_builder() -> FFI:
    builder = FFI()
    builder.embedding_api(API)
    builder.set_source("_egasp_bridge", "#include <stdint.h>")
    builder.embedding_init_code(INIT)
    return builder


def copy_distribution(distribution: importlib.metadata.Distribution, destination: Path) -> None:
    if distribution.metadata["Name"].lower() in _SKIP_DISTRIBUTIONS:
        return
    if distribution.files is None:
        raise ValueError(f"{distribution.metadata['Name']} 缺少文件清单")
    for entry in distribution.files:
        relative = Path(entry)
        if ".." in relative.parts or relative.suffix in _DEV_FILE_SUFFIXES:
            continue
        # 保留 NumPy 运行期 API 与原生库，排除自测、未使用的可选子模块和开发文件。
        if relative.parts[0] == "numpy" and (
            relative.name == "conftest.py" or any(part in _NUMPY_SKIP_PARTS for part in relative.parts[1:-1])
        ):
            continue
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(distribution.locate_file(entry), target)


def validate_runtime_archive(archive: Path) -> None:
    with archive.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != RUNTIME_SHA256:
            raise ValueError(
                f"嵌入运行时 ZIP 的 SHA-256 与锁定值不符：{archive}"
                "（请删除后重新下载，或用 --runtime-archive 指定正确的本地 ZIP）"
            )


def default_runtime_archive(*, offline: bool) -> Path:
    archive = ROOT / "downloads" / RUNTIME_NAME
    if archive.is_file():
        return archive
    if offline:
        raise FileNotFoundError(
            f"离线构建缺少嵌入运行时 {archive}；请将 ZIP 放入 downloads/，或用 --runtime-archive 指定本地 ZIP"
        )

    archive.parent.mkdir(parents=True, exist_ok=True)
    _step(f"本地缺少嵌入运行时，正在从 python.org 下载 {RUNTIME_NAME}…")
    with TemporaryDirectory(dir=archive.parent, prefix="cpython-") as folder:
        downloaded = Path(folder) / RUNTIME_NAME
        with urlopen(RUNTIME_URL, timeout=30) as source, downloaded.open("wb") as target:
            shutil.copyfileobj(source, target)
        validate_runtime_archive(downloaded)
        downloaded.replace(archive)
    return archive


def resolve_locked_distribution(entry: dict[str, str], runtime_site: Path) -> importlib.metadata.Distribution | None:
    """按目标环境求值 marker 并取锁定版本的发行包；marker 为假返回 None，缺包报错。"""
    marker = entry.get("marker")
    if marker is not None and not Marker(marker).evaluate(_TARGET_MARKER_ENV):
        return None
    name = entry["name"]
    version = entry["version"]
    distributions = list(importlib.metadata.distributions(name=name, path=[str(runtime_site)]))
    distribution = next((item for item in distributions if item.version == version), None)
    if distribution is None:
        found = sorted({item.version for item in distributions})
        raise ValueError(
            f"私有运行时缺少锁定依赖 {name}=={version}（runtime-site 找到：{found or '无'}）；"
            "请使用 make build 准备锁定环境，或通过 --runtime-site 指定其 site-packages"
        )
    return distribution


def runtime_members(names: list[str]) -> list[str]:
    """从嵌入运行时 ZIP 成员中筛出需要解压的文件。"""
    return [name for name in names if name not in RUNTIME_SKIP_FILES]


def stdlib_member_kept(name: str) -> bool:
    """判断标准库 ZIP 成员是否需要保留。"""
    top = name.split("/", 1)[0]
    return top not in _STDLIB_SKIP_DIRS and name not in _STDLIB_SKIP_MODULES


def prune_stdlib_archive(archive: Path) -> int:
    """重写标准库 ZIP，剔除 egasp 私有运行时用不到的标准库模块。"""
    removed = 0
    with ZipFile(archive) as source:
        kept = [info for info in source.infolist() if stdlib_member_kept(info.filename)]
        removed = len(source.infolist()) - len(kept)
        temporary = archive.with_name(archive.name + ".tmp")
        with ZipFile(temporary, "w", compression=ZIP_DEFLATED, compresslevel=9) as target:
            for info in kept:
                data = source.read(info.filename)
                if info.is_dir():
                    target.writestr(info, b"")
                else:
                    target.writestr(info.filename, data)
    temporary.replace(archive)
    return removed


def stage_runtime(archive: Path, runtime_site: Path, output: Path) -> None:
    validate_runtime_archive(archive)
    with ZipFile(archive) as zf:
        for member in (PYTHON_DLL, PYTHON_ZIP):
            if member not in zf.namelist():
                raise ValueError(f"嵌入运行时 ZIP 缺少必需成员 {member}: {archive}")
        # 私有运行时由 egasp.exe 和桥接 DLL 启动，只使用常规 CPython ABI，
        # 并排除构建脚本与 egasp 用不到的标准库扩展以减小安装包体积。
        zf.extractall(output, members=runtime_members(zf.namelist()))
    stdlib_archive = output / PYTHON_ZIP
    removed = prune_stdlib_archive(stdlib_archive)
    print(
        f"    - 已裁剪标准库模块 {removed} 项，{PYTHON_ZIP} 剩余 {stdlib_archive.stat().st_size / 1024 / 1024:.2f} MB",
        flush=True,
    )
    packages = output / "packages"
    packages.mkdir()
    (output / PYTHON_PTH).write_text(f"{PYTHON_ZIP}\n.\npackages\n", encoding="ascii")
    shutil.copytree(
        ROOT / "src/egasp",
        packages / "egasp",
        ignore=shutil.ignore_patterns(*PACKAGE_IGNORE_PATTERNS),
    )
    shutil.copy2(ROOT / "LICENSE", output / "EGASP-LICENSE.txt")
    copy_distribution(importlib.metadata.distribution("cffi"), packages)
    lock = subprocess.check_output(
        [
            "uv",
            "export",
            "--offline",
            "--locked",
            "--no-dev",
            "--no-emit-project",
            "--format",
            "pylock.toml",
            # uv.lock 以官方 PyPI 为源；固定索引，避免本机镜像环境触发 --locked 误判。
            "--default-index",
            "https://pypi.org/simple",
        ],
        cwd=ROOT,
        encoding="utf-8",
        errors="replace",
    )
    for entry in tomllib.loads(lock)["packages"]:
        distribution = resolve_locked_distribution(entry, runtime_site)
        if distribution is not None:
            copy_distribution(distribution, packages)


def build_cli(compiler: str, output: Path) -> None:
    work = output / "build"
    icon = (ROOT / "src/egasp/data/egasp.ico").as_posix()
    (work / "egasp_cli.rc").write_text(f'1 ICON "{icon}"\n', encoding="utf-8-sig")
    subprocess.run(["rc.exe", "/nologo", "/fo", "egasp_cli.res", "egasp_cli.rc"], cwd=work, check=True)
    python = Path(sys.base_prefix)
    executable = output / "egasp.exe"
    subprocess.run(
        [
            compiler,
            "/nologo",
            "/W4",
            f"/I{python / 'include'}",
            f"/Fe:{executable}",
            str(Path(__file__).with_name("egasp_cli.c")),
            "egasp_cli.res",
            "/link",
            f"/LIBPATH:{python / 'libs'}",
            PYTHON_LIB,
        ],
        cwd=work,
        check=True,
    )
    version = subprocess.check_output([str(executable), "--version"], cwd=work, text=True, errors="replace", timeout=30)
    result = subprocess.check_output([str(executable), "--format", "json", "25"], cwd=work, timeout=30)
    expected = runpy.run_path(str(ROOT / "src/egasp/version.py"))["__version__"]
    if version.strip().split()[-1] != expected:
        raise RuntimeError("egasp.exe 自检未通过：版本号与源码版本不一致")
    payload = json.loads(result)
    record = (payload.get("results") or [{}])[0]
    expected_values = {
        "rho": 1064.7333959645464,
        "cp": 3368.830673953867,
        "k": 0.3849307978678482,
        "mu": 0.0034544592237238047,
        "h": -187512.9588412971,
        "s": -289.3190911006973,
    }
    for name, target in expected_values.items():
        actual = record.get(name)
        if not isinstance(actual, (int, float)) or abs(actual - target) > max(1e-6, abs(target) * 1e-6):
            raise RuntimeError(f"egasp.exe 自检未通过：{name} 预期 {target}，实际 {actual}")
    if payload.get("dataset") != "tp5":
        raise RuntimeError(f"egasp.exe 自检未通过：数据集预期 tp5，实际 {payload.get('dataset')!r}")
    table = subprocess.run(
        [str(executable), "25"],
        cwd=work,
        text=True,
        errors="replace",
        capture_output=True,
        timeout=30,
        check=False,
    )
    if table.returncode != 0 or "1064.73" not in table.stdout:
        raise RuntimeError(f"egasp.exe 表格输出自检未通过：rc={table.returncode}，stdout={table.stdout[:200]!r}")


def verify_failures(probe: Path, output: Path) -> None:
    """在隔离副本上检查缺文件行为，保留完整构建产物。"""
    with TemporaryDirectory(dir=output.parent, prefix="EGASP 隔离验证 ") as folder:
        bundle = Path(folder) / "私有运行时"
        shutil.copytree(output, bundle, ignore=shutil.ignore_patterns("build", "__pycache__"))
        command = [str(probe), str(bundle / "egasp_bridge.dll")]
        subprocess.run(command, cwd=folder, check=True, timeout=30)
        _ok("路径兼容性：移到含中文和空格的目录后，私有运行时加载及密度计算通过。")
        failures = {"egasp_bridge.dll": 2, PYTHON_DLL: 2, "packages/numpy": 3}
        for relative, expected in failures.items():
            path = bundle / relative
            disabled = path.with_name(f"{path.name}.disabled")
            path.rename(disabled)
            try:
                result = subprocess.run(command, cwd=folder, capture_output=True, timeout=30, check=False)
                if result.returncode != expected:
                    diagnostic = (result.stderr or result.stdout).decode(errors="replace").strip()
                    raise RuntimeError(
                        f"隔离验证未通过：缺少 {relative} 时预期退出码 {expected}，实际为 {result.returncode}\n"
                        f"探针诊断：{diagnostic or '无输出'}"
                    )
                _ok(f"缺文件检查：移除 {relative} 后，探针按预期拒绝运行（退出码 {expected}）。")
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
    if sys.platform != "win32" or struct.calcsize("P") != 8 or sys.version_info[:3] != _PYTHON_VERSION_PARTS:
        parser.error(f"仅支持 Windows x64 + CPython {PYTHON_VERSION}，当前运行环境不符")
    compiler = shutil.which("cl.exe")
    if compiler is None:
        parser.error("未找到 cl.exe（MSVC x64 工具链），请在 VS x64 开发者命令行环境中运行")
    if output.exists() and any(output.iterdir()):
        parser.error(f"输出目录必须为空：{output}")

    try:
        _step("准备 CPython 私有运行时（嵌入包 + 源码与锁定依赖）…")
        archive = args.runtime_archive or default_runtime_archive(offline=args.offline)
        output.mkdir(parents=True, exist_ok=True)
        stage_runtime(archive, args.runtime_site, output)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"✗ 私有运行时准备失败：{exc}\n")
    _ok(f"私有运行时已就绪：{output}")

    _step("编译桥接 DLL egasp_bridge.dll…")
    builder.compile(tmpdir=str(output / "build"), target=str(output / "egasp_bridge.dll"), verbose=True)

    _step("编译命令行 egasp.exe 并自检版本与物性查询…")
    build_cli(compiler, output)

    _step("编译探针并运行桥接 DLL 自检…")
    probe = output / "build/egasp_probe.exe"
    subprocess.run(
        [
            compiler,
            "/nologo",
            "/W4",
            f'/DEGASP_PYTHON_DLL=L"{PYTHON_DLL}"',
            f"/Fe:{probe}",
            str(Path(__file__).with_name("spreadsheet_probe.c")),
        ],
        cwd=probe.parent,
        check=True,
    )
    subprocess.run([str(probe), str(output / "egasp_bridge.dll")], check=True, timeout=30)
    _ok("原始载荷：ABI 和私有 Python 路径正确，25 °C、乙二醇体积分数 50% 的密度为 1064.73 kg/m³。")
    _ok("异常输入：超范围温度返回预期错误，保留原输出值。")
    verify_failures(probe, output)
    _ok(f"桥接载荷构建完成：{output}")


if __name__ == "__main__":
    main()
