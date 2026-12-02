"""便携发布 zip 打包 — 把 PyInstaller onedir 产物压成 winget 可用的归档。

产物：仓库根 ``egasp-<version>-windows-x64.zip``，归档顶层目录为 ``egasp/``，
嵌套可执行文件路径 ``egasp/egasp.exe``（与 winget 清单 ``RelativeFilePath`` 一致）。
本脚本只做压缩，不重新编译；输入必须是 ``dist/egasp/`` 下已生成的 onedir 产物。

用法：
    uv run python tools/build/pack_zip.py windows --arch x64
"""

from __future__ import annotations

import argparse
import shutil
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import PROJECT_NAME, ROOT_DIR, __version__  # noqa: E402
from shared.utils import console  # noqa: E402


def format_size(size_bytes: int) -> str:
    """把字节数格式化为可读的 B/KB/MB/GB 字符串。"""
    size = float(size_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} TB"


def zip_release(platform: str, arch: str = "x64") -> bool:
    """校验 onedir 产物并打包便携 zip；失败返回 ``False``。"""
    dist_dir = ROOT_DIR / "dist" / PROJECT_NAME
    zip_name = f"{PROJECT_NAME}-{__version__}-{platform}-{arch}.zip"
    zip_path = ROOT_DIR / zip_name
    staging_dir = ROOT_DIR / "staging_release"
    staging_app_dir = staging_dir / PROJECT_NAME

    console.rule(f"[bold]📦 便携打包 - {platform}-{arch}[/]")

    console.print("正在验证 dist 目录...", style="status")
    if not dist_dir.exists():
        console.print(f"✗ dist 目录不存在: {dist_dir}", style="error")
        return False
    console.print(f"✓ dist 目录已确认: {dist_dir}", style="success")

    exe_name = f"{PROJECT_NAME}.exe"
    exe_path = dist_dir / exe_name
    console.print("正在验证可执行文件...", style="status")
    if not exe_path.exists():
        console.print(f"✗ 可执行文件不存在: {exe_path}", style="error")
        return False
    console.print(f"✓ 可执行文件已确认: {exe_path}", style="success")

    console.print("正在清理旧文件...", style="status")
    if zip_path.exists():
        zip_path.unlink()
        console.print(f"已删除旧的压缩包: {zip_path}", style="info")
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
        console.print(f"已删除旧的临时目录: {staging_dir}", style="info")
    console.print("✓ 清理完成", style="success")

    console.print("正在创建临时目录...", style="status")
    staging_app_dir.mkdir(parents=True, exist_ok=True)
    console.print(f"✓ 临时目录已创建: {staging_app_dir}", style="success")

    console.print("正在复制文件...", style="status")
    shutil.copytree(dist_dir, staging_app_dir, dirs_exist_ok=True)
    shutil.copy2(ROOT_DIR / "LICENSE", staging_app_dir)
    console.print("✓ 文件复制完成", style="success")

    console.print("正在创建压缩包...", style="status")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in staging_app_dir.rglob("*"):
            if file_path.is_file():
                arcname = file_path.relative_to(staging_dir)
                zf.write(file_path, arcname)
    console.print(f"✓ 压缩包已创建: {zip_path}", style="success")

    console.print("正在清理临时目录...", style="status")
    shutil.rmtree(staging_dir)
    console.print("✓ 临时目录已删除", style="success")

    file_size = zip_path.stat().st_size
    console.print("\n🎉 便携打包成功！", style="success")
    console.print(f"压缩包路径: {zip_path}", style="info")
    console.print(f"文件大小: {format_size(file_size)}", style="info")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=f"{PROJECT_NAME} 便携打包工具 v{__version__}")
    parser.add_argument("platform", choices=["windows"], help="目标平台（本期仅 Windows x64）")
    parser.add_argument(
        "--arch",
        choices=["x64"],
        default="x64",
        help="目标架构（默认 x64）",
    )
    args = parser.parse_args()

    try:
        if not zip_release(args.platform, args.arch):
            sys.exit(1)
    except KeyboardInterrupt:
        console.print("\n⚠️ 用户中断操作 (Ctrl+C)，程序已终止", style="warning")
        sys.exit(1)
    except SystemExit:
        raise
    except BaseException as exc:  # noqa: BLE001 - 入口兜底，对齐 pack_binary.py
        console.print("\n💥 发生未知异常！", style="error")
        console.print(f"异常类型: {type(exc).__name__}", style="error")
        console.print(f"异常内容: {exc!s}", style="error")
        console.print_exception()
        sys.exit(1)


if __name__ == "__main__":
    main()
