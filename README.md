# EGASP — DOWTHERM SR-1 水溶液物性计算

计算乙二醇水溶液的**密度、比热容、焓、导热系数、动力黏度**，并给出冰点、沸点，支持质量浓度与体积浓度相互换算。提供 Python 库、命令行（CLI）以及 Windows 下的 Excel / WPS 表格加载项三种使用方式。

[![License: GPL-3.0-or-later](https://img.shields.io/badge/License-GPL--3.0--or--later-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-%E2%89%A53.15-blue.svg)](https://www.python.org/)
[![PyPI](https://img.shields.io/badge/PyPI-egasp-yellow.svg)](https://pypi.org/project/egasp/)
[![GitHub Release](https://img.shields.io/github/v/release/YanMing-lxb/egasp?label=GitHub%20Release)](https://github.com/YanMing-lxb/egasp/releases)

## 特性

- **高性能批量求值**：固定浓度一次性编译物性表（LRU 缓存），NumPy 融合求值，一次调用拿到五属性数组。
- **双温度单位**：摄氏度 / 开尔文，单位偏移在编译期烘焙，热路径不做逐元素换算。
- **焓值反解**：由焓值安全反查温度，编译阶段校验焓值单调性。
- **明确异常体系**：数据缺失、超范围、NaN/Inf 等输入抛出明确异常，核心库不调用 `sys.exit`。
- **多端可用**：Python 库、交互式 / 非交互 CLI（表格与 JSON 输出）、Windows x64 Excel / WPS 加载项。

## 快速上手

### Python 库

要求 CPython 3.15 或更新版本。

```powershell
uv add egasp
```

```python
import numpy as np
from egasp import compile_mixture

cm = compile_mixture(0.5)          # 体积浓度 50%，摄氏度
rho = cm.rho(25)                   # 密度 kg/m³，≈ 1071.11
rho_arr, cp_arr, h_arr, k_arr, mu_arr = cm.evaluate(np.linspace(-30, 120, 1000))
T_back = cm.temperature_from_h(191045.0)   # 焓反解温度，≈ 25.0 °C
```

### 命令行（CLI）

安装后打开新终端：

```powershell
egasp --version
egasp --format json 25                       # 体积浓度 50%，25 °C，JSON 输出
egasp -qt mass -qv 0.3 10 20 30              # 质量浓度 30%，多温度查询
egasp -u K 298.15                            # 开尔文输入（298.15 K = 25 °C）
egasp                                        # 不带参数进入交互模式
```

### Excel / WPS 表格

适用于 Windows x64 Excel 和支持 VBA 的 Windows x64 WPS 表格。从 [GitHub Releases](https://github.com/YanMing-lxb/egasp/releases) 下载 `egasp-<版本>-windows-x64.exe` 安装，重启表格后在单元格输入：

```
=EGASP("rho","vf",50%,25)
```

预期结果 `1071.11`。安装包同时提供 CLI，并内置私有 Python 运行时；没有兼容的 Office 宿主时仍可使用命令行。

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

- 温度节点：`-35 ~ 125 °C`，步长 5 °C（开尔文模式 238.15 ~ 398.15 K）。
- 浓度节点：体积 / 质量分数 `0.1 ~ 0.9`，非节点值沿浓度方向双线性插值。
- 物性数据来源：[Dowtherm SR-1 / Ethylene Glycol 物性表](https://www.glycolsales.com.au/dowtherm/dowtherm-sr-1/)。
