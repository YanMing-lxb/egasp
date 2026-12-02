"""PyInstaller onedir 二进制打包与构建清理。

用法：
    uv run python tools/build/pack_binary.py pack   # 打包 → dist/egasp/
    uv run python tools/build/pack_binary.py clean  # 清理 build/dist/spec
"""

from __future__ import annotations

import glob
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import (  # noqa: E402
    DATA_DIR,
    ENTRY_POINT,
    ICON_FILE,
    PROJECT_NAME,
    ROOT_DIR,
    SRC_LOCALE_DIR,
    __version__,
)
from shared.utils import PerformanceTracker, console, delete_folder, run_command  # noqa: E402

tracker = PerformanceTracker()


def _check_icon() -> bool:
    if ICON_FILE.exists():
        return True
    console.print(f"⚠️ 图标文件不存在: {ICON_FILE}", style="warning")
    return False


def pack_app(entry_point: Path, data_dir: Path, locale_dir: Path) -> bool:
    """执行 PyInstaller onedir 打包。"""
    dist_dir = ROOT_DIR / "dist"
    work_dir = ROOT_DIR / "build"
    sep = os.pathsep

    for directory in (data_dir, locale_dir):
        if directory and not directory.exists():
            console.print(f"⚠️ 数据目录不存在: {directory}", style="warning")

    # 分组排除：每组都需过二进制冒烟与 pytest 门禁，失败即回退对应组。
    exclude_modules = [
        # A 组：numpy 源码未使用的子模块（基础数组运算不依赖 BLAS/LAPACK/随机数）。
        "numpy.f2py",
        "numpy.tests",
        "numpy.testing",
        "numpy.ma",
        "numpy.polynomial",
        "numpy.fft",
        "numpy.random",
        "numpy.doc",
        # B 组：开发期/构建期包，运行时源码不导入。
        "setuptools",
        "distutils",
        "_distutils_hack",
        "packaging",
        "babel",
        "pytest",
        "pluggy",
        "iniconfig",
        "pytest_benchmark",
        "win32ctypes",
        "pywin32",
        "altgraph",
        "pefile",
        # C 组：rich 的可选惰性依赖（本程序未使用 Markdown/Syntax 高亮路径）。
        "pygments",
        "markdown_it",
        "mdurl",
        # D 组：未使用的标准库扩展（CLI 无网络、无多进程、无 XML/压缩包/哈希读取）。
        "ssl",
        "_ssl",
        "hashlib",
        "_hashlib",
        "multiprocessing",
        "_multiprocessing",
        "pyexpat",
        "_wmi",
        "bz2",
        "_bz2",
        "lzma",
        "_lzma",
        "socket",
        "_socket",
        "select",
        "decimal",
        "_decimal",
        "zstd",
        "_zstd",
    ]

    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--name",
        PROJECT_NAME,
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(work_dir),
        "--specpath",
        str(ROOT_DIR),
        "--onedir",
        "--noupx",
        # 源码不引用 Pillow：pillow 仅是图标重生成的 dev 依赖，排除 PIL 避免收进 _internal。
        "--exclude-module",
        "PIL",
    ]
    for module in exclude_modules:
        args.extend(["--exclude-module", module])

    console.print("ℹ️ 已禁用 UPX 压缩（避免系统 DLL NotCompressibleException 大段 WARNING）", style="info")

    if _check_icon():
        args.append(f"--icon={ICON_FILE.resolve()}")

    if data_dir and data_dir.exists():
        # 剔除源码目录遗留的陈旧字节码，避免随 add-data 进二进制。
        delete_folder(data_dir / "__pycache__")
        args.append(f"--add-data={data_dir.resolve()}{sep}data")
    # 仅在存在编译产物 .mo 时打包 locale；templates/*.pot 是开发期资源，不进二进制。
    if locale_dir and locale_dir.exists() and any(locale_dir.rglob("*.mo")):
        args.append(f"--add-data={locale_dir.resolve()}{sep}locale")

    args.extend([f"--paths={ROOT_DIR!s}", str(entry_point.resolve())])

    delete_folder(dist_dir / PROJECT_NAME)
    delete_folder(work_dir)

    success = run_command(
        command=args,
        success_msg=f"PyInstaller 打包成功 → [bold underline]dist/{PROJECT_NAME}[/]",
        error_msg="打包失败",
        process_name="打包应用程序",
    )

    if sys.platform == "win32":
        bin_path = dist_dir / PROJECT_NAME / f"{PROJECT_NAME}.exe"
    else:
        bin_path = dist_dir / PROJECT_NAME / PROJECT_NAME

    if success and bin_path.is_file():
        size_mb = bin_path.stat().st_size / (1024 * 1024)
        console.print(f"✓ 构建产物已生成: {bin_path} ({size_mb:.2f} MB)", style="success")
    elif success:
        console.print(f"✗ 构建产物不存在: {bin_path}", style="error")
        success = False

    warn_txt = work_dir / PROJECT_NAME / f"warn-{PROJECT_NAME}.txt"
    if warn_txt.is_file():
        console.print(f"ℹ️ PyInstaller missing modules 报告: {warn_txt}", style="info")

    return success


def clean_build() -> bool:
    """清理打包临时目录与 .spec 文件。"""
    delete_folder(ROOT_DIR / "build")
    delete_folder(ROOT_DIR / "dist")
    for spec in glob.glob(str(ROOT_DIR / "*.spec")):
        os.remove(spec)
        console.print(f"已删除 spec 文件: {spec}")
    return True


def pack() -> None:
    parser = __import__("argparse").ArgumentParser(description=f"{PROJECT_NAME} 打包工具 v{__version__}")
    parser.add_argument(
        "mode",
        nargs="?",
        default="pack",
        choices=["pack", "clean"],
        help="运行模式: pack(打包程序), clean(清理构建文件)",
    )
    args = parser.parse_args()

    if args.mode == "clean":
        clean_result, clean_data = tracker.execute_with_timing(clean_build, "清理构建文件")
        tracker.add_record(clean_data)
        tracker.generate_report()
        if clean_result:
            console.print("\n🎉 清理完成！", style="success")
        else:
            console.print("\n⚠️ 清理过程中出现问题，请检查上方日志", style="warning")
            sys.exit(1)
        return

    os.chdir(ROOT_DIR)
    if not ENTRY_POINT.exists():
        console.print(f"✗ 入口文件不存在: {ENTRY_POINT}", style="error")
        sys.exit(1)

    console.rule("[bold]📦 打包模式 (onedir)[/]")
    console.print("打包模式: onedir 目录", style="info")
    console.print(f"入口文件: {ENTRY_POINT}", style="info")

    pack_result, pack_data = tracker.execute_with_timing(
        lambda: pack_app(ENTRY_POINT, DATA_DIR, SRC_LOCALE_DIR), "打包程序"
    )
    tracker.add_record(pack_data)
    tracker.generate_report()

    if pack_result:
        console.print("\n🎉 所有操作成功完成！", style="success")
    else:
        console.print("\n⚠️ 部分操作失败，请检查上方日志", style="warning")
        sys.exit(1)


def main() -> None:
    try:
        pack()
    except KeyboardInterrupt:
        console.print("\n⚠️ 用户中断操作 (Ctrl+C)，程序已终止", style="warning")
        sys.exit(1)
    except SystemExit:
        raise
    except BaseException as exc:
        console.print(f"::error::pack failed: {type(exc).__name__}: {exc}", style="error")
        console.print("\n💥 发生未知异常！", style="error")
        console.print(f"异常类型: {type(exc).__name__}", style="error")
        console.print(f"异常内容: {exc!s}", style="error")
        console.print_exception()
        sys.exit(1)


if __name__ == "__main__":
    main()
