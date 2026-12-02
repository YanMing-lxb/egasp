"""纯 VBA Excel 加载项构建 — 复制 .bas/.xml 并尝试经 pywin32 生成 .xlam。

用法：
    uv run python tools/build/pack_addin.py
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import EXCEL_ADDIN_DIR, PROJECT_NAME, ROOT_DIR, __version__  # noqa: E402
from shared.utils import PerformanceTracker, console  # noqa: E402

# 必要的 VBA 模块（导入顺序即加载顺序）
VBA_MODULES: list[tuple[str, str]] = [
    ("EGASP_Cache.bas", "EGASP_Cache"),
    ("EGASP_Module.bas", "EGASP_Module"),
    ("EGASP_Register.bas", "EGASP_Register"),
    ("EGASP_Ribbon.bas", "EGASP_Ribbon"),
]

VBA_FILES: list[str] = [
    "EGASP_Cache.bas",
    "EGASP_Module.bas",
    "EGASP_Register.bas",
    "EGASP_Ribbon.bas",
    "customUI.xml",
]

README_CONTENT = """# EGASP Excel加载项(纯VBA版)

## 安装说明

### 前置要求
1. Excel 2010+
2. egasp.exe已添加到环境变量EGASP_BIN中

### 安装方法一：使用.xlam文件（推荐）

如果构建成功生成了`EGASP Addin.xlam`文件：

1. 打开Excel
2. 点击`文件` -> `选项` -> `加载项`
3. 在底部的`管理`下拉框中选择`Excel加载项`，点击`转到`
4. 点击`浏览`，选择`EGASP Addin.xlam`文件
5. 确保`EGASP Addin`已勾选，点击`确定`
6. 重启Excel

### 安装方法二：手动导入VBA模块

如果只有VBA源代码文件：

1. 打开Excel
2. 按下`Alt+F11`打开VBA编辑器
3. 点击`文件` -> `导入文件`
4. 按顺序导入以下文件：
   - `EGASP_Cache.bas`
   - `EGASP_Module.bas`
   - `EGASP_Register.bas`
   - `EGASP_Ribbon.bas`
5. 保存工作簿为`.xlam`格式（Excel加载项）
6. 按照方法一的步骤加载此.xlam文件

### 使用方法

在Excel单元格中直接使用以下函数：

```excel
=EG_PROPERTY("volume", 0.5, 25, "rho")  ' 通用物性参数查询
=EG_RHO("volume", 0.5, 25)  ' 密度
=EG_CP("volume", 0.5, 25)  ' 比热容
=EG_K("volume", 0.5, 25)  ' 导热系数
=EG_MU("volume", 0.5, 25)  ' 粘度
=EG_TF("volume", 0.5)  ' 冰点
=EG_TB("volume", 0.5)  ' 沸点
=EG_MASS("volume", 0.5, 25)  ' 质量浓度
=EG_VOL("mass", 0.5, 25)  ' 体积浓度
=EG_CLEAR_CACHE()  ' 清除缓存
=EG_CACHE_STATUS()  ' 缓存状态
=EG_INITIALIZE()  ' 初始化检查
```

### 参数说明

- **类型**: 'volume' (体积浓度) 或 'mass' (质量浓度)
- **浓度值**: 0.1 到 0.9 之间
- **温度**: -35°C 到 125°C 之间
- **属性名**:
  - rho, density: 密度
  - cp, specific_heat: 比热容
  - k, thermal_conductivity: 导热系数
  - mu, viscosity: 粘度
  - freezing, freezing_point: 冰点
  - boiling, boiling_point: 沸点
  - mass, mass_concentration: 质量浓度
  - volume, volume_concentration: 体积浓度

### 注意事项

1. 确保egasp.exe已添加到环境变量EGASP_BIN中
2. 首次使用建议先运行`=EG_INITIALIZE()`函数检查环境
3. 如果遇到问题，请查看Excel的宏安全设置，确保启用了宏
4. 加载项内置了缓存机制，重复计算相同参数会非常快
"""


class ExcelVBABuilder:
    """纯 VBA Excel 加载项构建器。"""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir
        self.excel_addin_dir = EXCEL_ADDIN_DIR

    def check_dependencies(self) -> bool:
        """检查 VBA 源文件是否齐备。"""
        console.print("[*] 检查VBA Excel加载项依赖项...")
        if not self.excel_addin_dir.exists():
            console.print(f"[-] Excel Add-in目录不存在: {self.excel_addin_dir}", style="error")
            return False

        missing = [name for name, _ in VBA_MODULES if not (self.excel_addin_dir / name).exists()]
        if missing:
            for name in missing:
                console.print(f"[-] 缺少必要文件: {name}", style="error")
            return False

        console.print("[+] 所有依赖项检查通过", style="success")
        return True

    def copy_vba_files(self) -> bool:
        """复制 VBA 源码与 customUI.xml，并写出 README。"""
        console.print("[*] 复制VBA源代码文件...")
        try:
            for file_name in VBA_FILES:
                src_file = self.excel_addin_dir / file_name
                if src_file.exists():
                    shutil.copy2(src_file, self.output_dir / file_name)
            self._create_readme()
            console.print("[+] VBA文件复制完成", style="success")
            return True
        except OSError as exc:
            console.print(f"[-] 复制VBA文件失败: {exc}", style="error")
            return False

    def _create_readme(self) -> None:
        readme_path = self.output_dir / "README.md"
        readme_path.write_text(README_CONTENT, encoding="utf-8")

    def create_xlam_file(self) -> bool:
        """尝试经 Excel COM 自动生成 .xlam；失败时保留 VBA 源码供手动导入。"""
        console.print("[*] 尝试自动创建.xlam Excel加载项文件...")
        self.copy_vba_files()

        excel = None
        workbook = None
        try:
            import win32com.client as win32  # type: ignore[import-untyped]

            try:
                excel = win32.gencache.EnsureDispatch("Excel.Application")
                excel.Visible = False
                excel.DisplayAlerts = False
                excel.ScreenUpdating = False
            except Exception as exc:  # noqa: BLE001 - COM 启动兜底
                console.print(f"[!] 无法启动Excel: {exc}", style="warning")
                console.print("[i] VBA源代码文件已准备好，您可以手动创建.xlam文件", style="info")
                return True

            try:
                workbook = excel.Workbooks.Add()
            except Exception:
                try:
                    workbook = excel.Workbooks.Add(-4167)  # xlWBATWorksheet
                except Exception as exc2:  # noqa: BLE001
                    console.print(f"[!] 无法创建Excel工作簿: {exc2}", style="warning")
                    console.print("[i] VBA源代码文件已准备好，您可以手动创建.xlam文件", style="info")
                    if excel:
                        try:
                            excel.Quit()
                        except OSError:
                            pass
                    return True

            vb_project = workbook.VBProject
            for file_name, module_name in VBA_MODULES:
                vba_file = self.excel_addin_dir / file_name
                vba_code = vba_file.read_text(encoding="utf-8")
                vb_component = vb_project.VBComponents.Add(1)  # 1 = vbext_ct_StdModule
                vb_component.Name = module_name
                vb_component.CodeModule.AddFromString(vba_code)

            xlam_path = self.output_dir / "EGASP Addin.xlam"
            workbook.SaveAs(str(xlam_path), FileFormat=55)  # 55 = xlOpenXMLAddIn
            console.print(f"[+] .xlam文件已创建: {xlam_path}", style="success")
            return True

        except ImportError:
            console.print("[!] 未安装pywin32，跳过自动创建.xlam文件", style="warning")
            console.print("[i] VBA源代码文件已准备好，您可以手动创建.xlam文件", style="info")
            return True
        except Exception as exc:  # noqa: BLE001 - COM 流程兜底
            console.print(f"[!] 自动创建.xlam文件失败: {exc}", style="warning")
            console.print("[i] VBA源代码文件已准备好，您可以手动创建.xlam文件", style="info")
            return True
        finally:
            if workbook:
                try:
                    workbook.Close(SaveChanges=False)
                except OSError:
                    pass
            if excel:
                try:
                    excel.ScreenUpdating = True
                    excel.Quit()
                except OSError:
                    pass


class BuildManager:
    """加载项构建管理器。"""

    def __init__(self) -> None:
        self.version = __version__
        self.dist_dir = ROOT_DIR / "dist"

    def build_excel_addin(self) -> bool:
        """构建纯 VBA Excel 加载项到 dist/excel_addin。"""
        console.rule(f"[bold]构建纯VBA Excel加载项(v{self.version})[/]")
        addin_dir = self.dist_dir / "excel_addin"

        console.print("[*] 开始构建纯VBA Excel加载项...")
        builder = ExcelVBABuilder(addin_dir)
        if addin_dir.exists():
            shutil.rmtree(addin_dir)
        addin_dir.mkdir(parents=True, exist_ok=True)

        if not builder.check_dependencies():
            return False
        if not builder.create_xlam_file():
            return False

        console.rule("[bold green]纯VBA Excel加载项构建完成！[/]")
        console.print(f"输出目录: {addin_dir}")
        console.print("\n使用说明:")
        console.print("  1. 确保egasp.exe已添加到环境变量EGASP_BIN中")
        console.print("  2. 打开Excel并按照README.md中的说明安装加载项")
        console.print("  3. 在单元格中使用EG_开头的函数")
        return True


def main() -> int:
    console.rule(f"[bold]{PROJECT_NAME} 纯VBA Excel加载项构建工具[/]")
    tracker = PerformanceTracker()
    try:
        manager = BuildManager()
        result, performance = tracker.execute_with_timing(manager.build_excel_addin, "构建纯VBA Excel加载项")
        tracker.add_record(performance)
        tracker.generate_report()
        return 0 if result else 1
    except Exception as exc:  # noqa: BLE001 - 入口兜底
        console.rule("[bold red]发生未知异常！[/]")
        console.print_exception(show_locals=True)
        console.print(f"异常类型: {type(exc).__name__}")
        console.print(f"异常内容: {exc!s}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
