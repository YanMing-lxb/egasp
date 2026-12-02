"""完整应用分发包构建 — 汇总二进制、VBA 加载项、环境脚本与 README，打成 7z。

用法：
    uv run python tools/build/app_builder.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import (  # noqa: E402
    BAT_PATH,
    PROJECT_NAME,
    ROOT_DIR,
    __version__,
)
from shared.utils import PerformanceTracker, console  # noqa: E402

from build.pack_addin import ExcelVBABuilder  # noqa: E402


def _print_step(text: str) -> None:
    console.print(f"[*] {text}")


def _print_success(text: str) -> None:
    console.print(f"[+] {text}", style="success")


def _print_error(text: str) -> None:
    console.print(f"[-] {text}", style="error")


def _print_warning(text: str) -> None:
    console.print(f"[!] {text}", style="warning")


class Builder:
    """构建基础类。"""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir
        self.version = __version__

    def create_output_directory(self) -> bool:
        _print_step(f"创建输出目录: {self.output_dir}")
        try:
            if self.output_dir.exists():
                shutil.rmtree(self.output_dir)
            self.output_dir.mkdir(parents=True, exist_ok=True)
            _print_success(f"输出目录已创建: {self.output_dir}")
            return True
        except OSError as exc:
            _print_error(f"创建输出目录失败: {exc}")
            return False


class FullAppBuilder(Builder):
    """完整应用构建器：复制 dist/egasp 下的二进制与依赖。"""

    def __init__(self, output_dir: Path) -> None:
        super().__init__(output_dir)
        self.exe_dir = ROOT_DIR / "dist" / PROJECT_NAME

    def check_dependencies(self) -> bool:
        _print_step("检查完整应用依赖项...")
        exe_file = self.exe_dir / f"{PROJECT_NAME}.exe"
        if not exe_file.exists():
            _print_error(f"可执行文件不存在: {exe_file}")
            _print_error("请先运行 'make build' 生成可执行文件")
            return False
        _print_success("所有依赖项检查通过")
        return True

    def copy_executable(self) -> bool:
        _print_step("复制可执行文件...")
        try:
            for item in self.exe_dir.iterdir():
                if item.is_file():
                    shutil.copy2(item, self.output_dir / item.name)
                elif item.is_dir():
                    shutil.copytree(item, self.output_dir / item.name)
            _print_success("可执行文件复制完成")
            return True
        except OSError as exc:
            _print_error(f"复制可执行文件失败: {exc}")
            return False


class BuildManager:
    """完整应用打包管理器。"""

    def __init__(self) -> None:
        self.version = __version__
        self.dist_dir = ROOT_DIR / "dist"

    def build_full_app(self) -> bool:
        console.rule(f"[bold]构建完整应用版本 (v{self.version})[/]")
        full_app_dir = self.dist_dir / f"egasp-v{self.version}"

        _print_step("开始构建完整应用版本...")

        _print_step("1. 创建输出目录")
        if not Builder(full_app_dir).create_output_directory():
            return False

        _print_step("2. 复制可执行文件")
        app_builder = FullAppBuilder(full_app_dir)
        if not app_builder.check_dependencies():
            _print_error("缺少可执行文件，无法继续")
            return False
        if not app_builder.copy_executable():
            return False

        _print_step("3. 复制Excel VBA加载项文件")
        addin_dir = full_app_dir / "excel_addin"
        addin_dir.mkdir()
        legacy = ExcelVBABuilder(addin_dir)
        if not legacy.check_dependencies() or not legacy.copy_vba_files():
            return False
        legacy_workbook = self.dist_dir / "excel_addin" / "EGASP Addin.xlam"
        if legacy_workbook.is_file():
            shutil.copy2(legacy_workbook, addin_dir)
        shutil.copy2(ROOT_DIR / "LICENSE", full_app_dir)

        _print_step("5. 复制环境变量配置脚本")
        try:
            if BAT_PATH.exists():
                shutil.copy2(BAT_PATH, full_app_dir / BAT_PATH.name)
                _print_success("环境变量配置脚本复制完成")
            else:
                _print_error(f"环境变量配置脚本不存在: {BAT_PATH}")
                return False
        except OSError as exc:
            _print_error(f"复制主安装脚本失败: {exc}")
            return False

        _print_step("6. 整合并复制README文件")
        self._compose_readme(full_app_dir)

        _print_step("7. 创建7z包")
        zip_path = self.dist_dir / f"egasp-v{self.version}.7z"
        if not self._create_zip_package(full_app_dir, zip_path):
            return False

        console.rule("[bold green]完整应用版本构建完成！[/]")
        console.print(f"输出目录: {full_app_dir}")
        console.print(f"7z包: {zip_path}")
        console.print("\n使用说明:")
        console.print(f"  1. 解压 {zip_path}")
        console.print("  2. 运行 configure_egasp_env.bat 配置EGASP环境变量")
        console.print("  3. 运行 egasp.exe 启动主程序")
        console.print("  4. 旧版 VBA 加载项安装说明见 excel_addin/README.md")
        return True

    def _compose_readme(self, full_app_dir: Path) -> None:
        (full_app_dir / "README.md").write_text(
            "# EGASP 旧版迁移包\n\n"
            "- 用 `egasp.exe --version` 验证 CLI。\n"
            "- 旧版 VBA 的安装说明见 [excel_addin/README.md](excel_addin/README.md)。\n"
            "- 当前表格安装包见 [EGASP Releases](https://github.com/YanMing-lxb/egasp/releases)。\n"
            "- 许可证见 [LICENSE](LICENSE)。\n",
            encoding="utf-8",
        )
        _print_success("README文件整合完成")

    def _check_7zip_availability(self) -> bool:
        _print_step("检查7zip可用性...")
        try:
            result = subprocess.run(["7z", "--help"], capture_output=True, text=True, check=False)
            if result.returncode == 0:
                _print_success("7zip可用")
                return True
            _print_error("7zip不可用，请确保7zip已安装并添加到系统PATH中")
            return False
        except FileNotFoundError:
            _print_error("7zip未找到，请确保7zip已安装并添加到系统PATH中")
            return False
        except OSError as exc:
            _print_error(f"检查7zip时出错: {exc}")
            return False

    def _create_zip_package(self, output_dir: Path, zip_path: Path) -> bool:
        if not self._check_7zip_availability():
            return False
        _print_step(f"创建分发包: {zip_path}")
        try:
            cmd = [
                "7z",
                "a",
                "-t7z",
                "-mx=9",
                str(zip_path),
                str(output_dir) + r"\*",
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if result.returncode == 0:
                size_kb = zip_path.stat().st_size / 1024
                _print_success(f"分发包创建完成: {zip_path} ({size_kb:.1f} KB)")
                return True
            _print_error(f"7zip打包失败: {result.stderr}")
            return False
        except OSError as exc:
            _print_error(f"创建分发包失败: {exc}")
            return False


def build_full_app() -> bool:
    return BuildManager().build_full_app()


def main() -> int:
    console.rule(f"[bold]{PROJECT_NAME} 完整应用构建器[/]")
    tracker = PerformanceTracker()
    try:
        result, performance = tracker.execute_with_timing(build_full_app, "构建完整应用版本")
        tracker.add_record(performance)
        tracker.generate_report()
        return 0 if result else 1
    except Exception as exc:  # noqa: BLE001 - 入口兜底
        console.rule("[bold red]💥 发生未知异常！[/]")
        console.print_exception(show_locals=True)
        console.print(f"异常类型: {type(exc).__name__}")
        console.print(f"异常内容: {exc!s}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
