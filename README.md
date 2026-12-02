# EGASP 乙二醇水溶液物性计算

计算密度、比热、焓、导热系数、黏度和冰沸点，并在质量浓度与体积浓度之间换算。

## Excel / WPS 工作簿

适用于 Windows x64 Excel 和具备 VBA 能力的 Windows x64 WPS 表格。发布后从 [GitHub Releases](https://github.com/YanMing-lxb/egasp/releases) 下载 `egasp-spreadsheet-<版本>-windows-x64.exe`。安装后重启表格，输入 `=EG_RHO("volume",50%,25)`，应得到 `1071.11`。

[安装、升级、卸载和旧表迁移](docs/spreadsheet_setup.md) · [旧版 VBA 说明](docs/legacy_spreadsheet.md)

## Windows CLI

使用 WinGet 安装便携版，或在同版本的 GitHub Release 下载 `egasp-<版本>-windows-x64.zip`。

```powershell
winget install --id YanMing-lxb.EGASP --exact
egasp --format json 25
```

升级用 `winget upgrade --id YanMing-lxb.EGASP --exact`。卸载用 `winget uninstall --id YanMing-lxb.EGASP --exact`。手工解压的便携版可通过重新解压升级，移除解压目录即可卸载。

## Python 开发

使用 CPython 3.15 或更新版本。在你的项目中执行 `uv add egasp`，然后验证安装。

```powershell
uv run python -c "from egasp import compile_mixture; print(compile_mixture(0.5).rho(25))"
```

升级用 `uv lock --upgrade-package egasp` 后执行 `uv sync`。从项目移除依赖用 `uv remove egasp`。

[快速入门](docs/quickstart.md) · [Python API 参考](docs/api_reference.md)

## 开发与发布

在本仓库使用 `uv sync --locked --dev`，用 `make help` 查看可用入口。

[表格版构建与验收](docs/spreadsheet_build.md) · [发布流程](docs/release.md) · [变更记录](CHANGELOG.md) · [GPL-3.0-or-later](LICENSE)

## 来源

https://www.glycolsales.com.au/dowtherm/dowtherm-sr-1/
