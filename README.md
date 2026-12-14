# EGASP — 乙二醇水溶液物性计算（TP5 / SR-1）

计算乙二醇水溶液的**密度、比热容、焓、导热系数、动力黏度**，并给出冰点、沸点，支持质量浓度与体积浓度相互换算。提供 Python 库、命令行（CLI）以及 Windows 下的 Excel / WPS 表格加载项三种使用方式。

[![License: GPL-3.0-or-later](https://img.shields.io/badge/License-GPL--3.0--or--later-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-%E2%89%A53.15-blue.svg)](https://www.python.org/)
[![PyPI](https://img.shields.io/badge/PyPI-egasp-yellow.svg)](https://pypi.org/project/egasp/)
[![GitHub Release](https://img.shields.io/github/v/release/YanMing-lxb/egasp?label=GitHub%20Release)](https://github.com/YanMing-lxb/egasp/releases)

## 特性

- **双数据源**：默认 `EGW-TP5 0.1.15`；`EGASP(dataset="sr1")` 或 `compile_mixture(..., "sr1")` 切换到 `EGW-SR1 0.1.4`。两者使用同一套运行时数组名、形状、dtype 和按名取物性接口；`nu/alpha/Pr` 不入包，按需由 `rho/mu/cp/k` 现算。
- **按名取物性**：固定浓度表 `property_names` 明确为 `rho/mu/cp/k/h`，禁止位置索引。
- **双温度单位**：摄氏度 / 开尔文；`prop()` 在入口做单位换算。
- **质量分级**：每个节点带 `supported/limited/extrapolated/no_data/not_applicable`，不做隐式区间推断。
- **明确异常体系**：超范围、NaN/Inf、相态无效等输入抛出明确异常或返回 NaN，核心库不调用 `sys.exit`。
- **多端可用**：Python 库、交互式 / 非交互 CLI（表格与 JSON 输出）、Windows x64 Excel / WPS 加载项。

## 快速上手

### Python 库

要求 CPython 3.15 或更新版本。

```powershell
uv add egasp
```

```python
import numpy as np
from egasp import EGASP, compile_mixture, compile_tp5_mixture

cm = compile_tp5_mixture(50.0)  # 默认 TP5，体积浓度 50%，摄氏度
rho = dict(zip(cm.property_names, cm.evaluate(25.0)))["rho"]  # kg/m³，≈ 1064.73
sr1 = compile_mixture(50.0, "sr1")  # SR-1，同一套接口
sr1_rho = dict(zip(sr1.property_names, sr1.evaluate(25.0)))["rho"]  # ≈ 1071.11

eg_sr1 = EGASP(dataset="sr1")
eg_sr1.prop(25.0, 0.5, "rho")
```

注意两个浓度入口的单位不同：`EGASP.prop()` / `props()` / `fb_props()` 接收 **0–1 小数分数**，而 `compile_mixture()` 接收 **0–100 体积百分数**；`compile_mixture(0.5)` 是 0.5 vol%，不是 50 vol%。

### 命令行（CLI）

安装后打开新终端：

```powershell
egasp --version
egasp --format json 25                       # 默认 TP5，体积浓度 50%，25 °C，JSON 输出
egasp -d sr1 25                              # 使用 SR-1 数据源
egasp -qt mass -qv 0.3 10 20 30              # 质量浓度 30%，多温度查询
egasp -u K 298.15                            # 开尔文输入（298.15 K = 25 °C）
egasp                                        # 不带参数进入交互模式
```

### Excel / WPS 表格

适用于 Windows x64 Excel 和支持 VBA 的 Windows x64 WPS 表格。从 [GitHub Releases](https://github.com/YanMing-lxb/egasp/releases) 下载 `egasp-<版本>-windows-x64.exe` 安装，重启表格后在单元格输入：

```
=EGASP("rho","vf",50%,25)
```

预期结果 `1064.73`。表格加载项默认使用 EGW-TP5；SR-1 通过 Python / CLI 的 `dataset="sr1"` 选择。安装包同时提供 CLI，并内置私有 Python 运行时；没有兼容的 Office 宿主时仍可使用命令行。

## 安装与分发

| 渠道 | 说明 |
|---|---|
| Windows 安装程序 | Releases 页下载 `egasp-<版本>-windows-x64.exe`，可选 Excel / WPS / PATH，支持简体中文与 English |
| Python 分发包 | wheel / sdist，通过 `uv` 或 `pip` 安装；升级用 `uv lock --upgrade-package egasp` 后 `uv sync` |

安装选项、WinGet / 静默安装与首次设置见 [表格版安装指南](docs/spreadsheet_setup.md)。

## 使用文档

- [CLI 与 Python 快速入门](docs/quickstart.md)
- [Python API 参考](docs/api_reference.md)
- [Excel / WPS 公式参考](docs/spreadsheet_functions.md)
- [数据分发口径](docs/data_policy.md)

## 开发与发布

在本仓库准备开发环境：

```powershell
uv sync --locked --dev
make help        # 查看可用目标
```

常用入口：`make build`（构建 Excel/WPS 安装程序）、`make whl`（构建 wheel / sdist）、`make inswhl ARGS=--check`（核对待安装的本地 wheel）、`make release-build`（安装程序与 Python 分发包一并构建）。

Windows 安装器通过 pyOpenVBA 从源码生成加载项，打包机无需安装 Excel 或 WPS。

- [表格版构建与验收](docs/spreadsheet_build.md)
- [发布流程](docs/release.md)
- [变更记录](CHANGELOG.md)
- [许可证](LICENSE)（GPL-3.0-or-later）

## 文档导航

| 文档 | 内容 |
|---|---|
| [快速入门](docs/quickstart.md) | Python API 与 CLI 的常用示例、参数说明、异常处理 |
| [API 参考](docs/api_reference.md) | Python 查询接口、物性单位、异常与数据边界 |
| [表格版安装](docs/spreadsheet_setup.md) | Excel / WPS 安装、首次设置、WinGet / 静默安装、升级卸载 |
| [Excel / WPS 公式参考](docs/spreadsheet_functions.md) | 工作表函数、参数、单位、单元格示例和错误诊断 |
| [表格版构建验收](docs/spreadsheet_build.md) | 嵌入包准备、桥接构建、宿主探针与安装包验收 |
| [发布流程](docs/release.md) | 候选草稿、双宿主验收、正式发布与失败恢复 |

## 数据范围与来源

- 默认数据源：`EGW-TP5`，21 × 176 网格（0–100 vol%，-50–125 °C，1 °C 步长），覆盖 0–100 vol%。
- 可选数据源：`EGW-SR1`，同一套 21 × 176 运行时数组；源表只覆盖 10–90 vol%、-35–125 °C，未覆盖格为 NaN，不做外推。0/5/95/100 vol% 的物性行无数据，但 0 vol% 的冰/沸点锚点保留。
- 质量↔体积统一用 20 °C 端点密度公式；两者 `h` 均以 0 °C 为 0。
- 物性数据来源：[Dowtherm SR-1 / Ethylene Glycol 物性表](https://www.glycolsales.com.au/dowtherm/dowtherm-sr-1/)；TP5 为基于文献拟合的网格，SR-1 为冻结表。
