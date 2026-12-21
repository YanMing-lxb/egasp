# EGASP — 乙二醇水溶液物性计算

计算乙二醇水溶液的**密度、比热容、导热系数、动力黏度、焓、熵**，并给出冰点、沸点，支持质量浓度与体积浓度相互换算。提供 Python 库、命令行（CLI）以及 Windows 下的 Excel / WPS 表格加载项三种使用方式。

[![License: GPL-3.0-or-later](https://img.shields.io/badge/License-GPL--3.0--or--later-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-%E2%89%A53.15-blue.svg)](https://www.python.org/)
[![PyPI](https://img.shields.io/badge/PyPI-egasp-yellow.svg)](https://pypi.org/project/egasp/)
[![GitHub Release](https://img.shields.io/github/v/release/YanMing-lxb/egasp?label=GitHub%20Release)](https://github.com/YanMing-lxb/egasp/releases)

## 特性

- **内嵌连续系数模型**：单一数据契约，六物性固定顺序 `rho, cp, k, mu, h, s`；`nu/alpha/Pr` 由 `rho/mu/cp/k` 现算。
- **唯一优雅 API**：固定浓度句柄 `Mixture` + 完整状态 `State` + `Property` / `PhaseStatus` 枚举 + 统一 T/h/s 坐标反解；不保留旧入口与兼容层。
- **双温度单位**：摄氏度 / 开尔文；构造 `Mixture(..., temperature_unit=...)` 后全链路保持一致。
- **覆盖边界明确**：`valid_range = 覆盖范围 ∩ 相区`，与物理冰点/沸点语义分离；超有效域统一抛 `PropertyOutOfRangeError`，不返回 NaN、不静默钳位。
- **高效内核**：标量单物性纯 Python 快路径不依赖 numpy；固定浓度批量求值按浓度收缩降复杂度，`properties` 直接返回 `(len(names), *T.shape)` 连续数组。
- **多端可用**：Python 库、交互式 / 非交互 CLI（表格与 JSON 输出）、Windows x64 Excel / WPS 加载项。

## 快速上手

### Python 库

要求 CPython 3.15 或更新版本。

```powershell
uv add egasp              # 标量单物性、状态查询、CLI 与表格桥接（仅标准库依赖）
uv add "egasp[array]"     # 额外启用多物性/数组/批量接口（numpy）
```

```python
import numpy as np
from egasp import Mixture, PROPERTY_NAMES, PhaseStatus

mix = Mixture(0.5)                     # 体积浓度 50%，°C，数据集 tp5
mix.property("rho", 25.0)              # 标量快路径 ≈ 1064.73 kg/m³
rows = mix.properties(np.array([0.0, 25.0, 50.0]))   # (6, 3)，行序 ρ, cp, k, mu, h, s
rows[0]                                # rho

state = mix.state(T=25.0)              # 完整 State（T/h/s 均可作为输入坐标）
state.h, state.s, state.derived()      # 比焓、比熵与 nu/alpha/pr
mix.temperature(h=state.h)             # 统一坐标反解：h -> T
mix.temperature(s=np.array([state.s])) # s -> 温度数组
mix.phase_status(120.0)                # PhaseStatus.PHASE_INVALID
mix.in_valid_range(25.0)               # True
mix.valid_range, mix.freezing_point, mix.boiling_point  # 有效温区与物理冰/沸点

mix_mass = Mixture(0.5272704841435676, fraction_type="mass")
mix_k = Mixture(0.5, temperature_unit="K")    # 开尔文全链路
mix_sr1 = Mixture(0.5, dataset="sr1")         # SR-1 仅 Python 库 API 提供
```

所有浓度参数统一使用 **0–1 小数分数**（`0.5` 表示 50%）。物性名仅接受 `rho/cp/k/mu/h/s`，固定顺序为 `rho, cp, k, mu, h, s`，无旧别名。标量单物性 `property()` 与 `state()` 不依赖 numpy；`properties()` 与数组查询需要安装 `egasp[array]`。超出有效域统一抛 `PropertyOutOfRangeError`。完整接口见 [API 参考](docs/api_reference.md)，精度边界见 [精度包线](docs/accuracy.md)。

### 命令行（CLI）

安装后打开新终端：

```powershell
egasp --version
egasp --format json 25                       # 体积浓度 50%，25 °C，JSON 输出
egasp -qt mass -qv 0.3 10 20 30              # 质量浓度 30%，多温度查询
egasp -u K 298.15                            # 开尔文输入（298.15 K = 25 °C）
egasp starccm 0.5                            # 导出 STAR-CCM+ Table(T) 物性表（K，rho/cp/k/mu）
egasp ccm                                    # 别名，默认体积分数 0.5 → egw50.csv
egasp                                        # 不带参数进入交互模式
```

`starccm`（别名 `ccm`）子命令按体积分数导出均匀 0.25 K 网格的 `Table(T)` CSV，表头为
`T_K,rho,cp,k,mu`，默认文件名为 `egw<体积百分比>.csv`（如 `egw50.csv`）；成功后在终端打印
导出摘要与「STAR-CCM+ 设置」教程，可直接在 STAR-CCM+ 中开启 Cubic Interpolation。网格设计与
设置步骤见 [STAR-CCM+ 物性表导出](docs/starccm.md)。

### Excel / WPS 表格

适用于 Windows x64 Excel 和支持 VBA 的 Windows x64 WPS 表格。从 [GitHub Releases](https://github.com/YanMing-lxb/egasp/releases) 下载 `egasp-<版本>-windows-x64.exe` 安装，重启表格后在单元格输入：

```
=EGASP("rho","vf",50%,25)
```

预期结果 `1064.73`。安装包同时提供 CLI，并内置私有 Python 运行时；没有兼容的 Office 宿主时仍可使用命令行。

## 安装与分发

| 渠道 | 说明 |
|---|---|
| Windows 安装程序 | Releases 页下载 `egasp-<版本>-windows-x64.exe`，可选 Excel / WPS / PATH，支持简体中文与 English |
| Python 分发包 | wheel / sdist，通过 `uv` 或 `pip` 安装；升级用 `uv lock --upgrade-package egasp` 后 `uv sync` |

安装选项、静默安装与首次设置见 [表格版安装指南](docs/spreadsheet_setup.md)。

## 使用文档

- [CLI 与 Python 快速入门](docs/quickstart.md)
- [Python API 参考](docs/api_reference.md)
- [精度包线](docs/accuracy.md)
- [Excel / WPS 公式参考](docs/spreadsheet_functions.md)

## 开发与发布

在本仓库准备开发环境（需要 `just`，如 `scoop install just` 或 `winget install Casey.Just`）：

```powershell
uv sync --locked --dev
just             # 查看可用目标
```

常用入口：`just check`（lint + test + 编译检查 + CLI 冒烟）、`just build`（构建 Excel/WPS 安装程序）、`just whl`（构建 wheel / sdist）、`just inswhl --check`（核对待安装的本地 wheel）、`just release-build`（安装程序与 Python 分发包一并构建）。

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
| [表格版安装](docs/spreadsheet_setup.md) | Excel / WPS 安装、首次设置、静默安装、升级卸载 |
| [Excel / WPS 公式参考](docs/spreadsheet_functions.md) | 工作表函数、参数、单位、单元格示例和错误诊断 |
| [STAR-CCM+ 物性表导出](docs/starccm.md) | `starccm` / `ccm` 子命令、温度网格设计与 `Table(T)` 设置步骤 |
| [表格版构建验收](docs/spreadsheet_build.md) | 嵌入包准备、桥接构建、宿主探针与安装包验收 |
| [发布流程](docs/release.md) | 候选草稿、双宿主验收、正式发布与失败恢复 |

## 数据范围与口径

- 内嵌连续系数模型，TP5 覆盖 0–100 vol%、-50–125 °C；六物性固定顺序 `rho, cp, k, mu, h, s`。
- 质量↔体积统一用 20 °C 端点密度公式（浓度换算参数来自数据契约）；`h`/`s` 的显热积分起点为 25 °C，叠加随浓度变化的非零绝对基准 `h0`/`s0`，同一浓度下取差值才有物理意义。
