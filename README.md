# EGASP — 乙二醇水溶液物性计算

计算乙二醇水溶液的**密度、比热容、焓、熵、导热系数、动力黏度**，并给出冰点、沸点，支持质量浓度与体积浓度相互换算。提供 Python 库、命令行（CLI）以及 Windows 下的 Excel / WPS 表格加载项三种使用方式。

[![License: GPL-3.0-or-later](https://img.shields.io/badge/License-GPL--3.0--or--later-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-%E2%89%A53.15-blue.svg)](https://www.python.org/)
[![PyPI](https://img.shields.io/badge/PyPI-egasp-yellow.svg)](https://pypi.org/project/egasp/)
[![GitHub Release](https://img.shields.io/github/v/release/YanMing-lxb/egasp?label=GitHub%20Release)](https://github.com/YanMing-lxb/egasp/releases)

## 特性

- **内嵌连续系数模型**：使用内嵌连续系数模型和按名取物性接口；`nu/alpha/Pr` 由 `rho/mu/cp/k` 现算。
- **按名取物性**：`property_names` 明确为 `rho/mu/cp/k/h/s`，推荐按名访问字段；内部列表/元组兼容保留位置访问。
- **双温度单位**：摄氏度 / 开尔文；`prop()` 在入口做单位换算。
- **覆盖边界明确**：覆盖 0–100 vol%、-50–125 °C；未覆盖工况返回 `NaN`，不做外推。
- **明确异常体系**：超范围、NaN/Inf、相态无效等输入抛出明确异常或返回 NaN，核心库不调用 `sys.exit`。
- **多端可用**：Python 库、交互式 / 非交互 CLI（表格与 JSON 输出）、Windows x64 Excel / WPS 加载项。

## 快速上手

### Python 库

要求 CPython 3.15 或更新版本。

```powershell
uv add egasp              # 标量查询、CLI 与表格桥接（仅标准库依赖）
uv add "egasp[array]"     # 额外启用数组/批量接口（numpy）
```

```python
from egasp import EGASP, compile_tp5_mixture, phase, derived

eg = EGASP()
eg.prop(25.0, 0.5, "rho")              # 标量快路径，kg/m³ ≈ 1064.73
eg.prop(25.0, 0.5272704841435676, "rho", query_type="mass")  # 也可按质量分数输入
res = eg.props(25.0, "volume", 0.5)    # PropsResult 十字段命名元组：推荐按名访问（支持 res[4] 与全字段解包）
res.rho, res.mass                      # 1064.73 kg/m³，质量分数 ≈ 0.5273
eg.state(25.0, "volume", 0.5).rho      # State 结果对象（含 phase）
eg.fb_props(0.5, temp_unit="K")        # 冰点/沸点以 K 返回
phase(25.0, "volume", 0.5)             # 相态：single_phase / phase_invalid
derived(25.0, "volume", 0.5)["pr"]     # nu / alpha / pr 派生量

cm = compile_tp5_mixture(0.5)          # 体积浓度 50%，摄氏度；可用 temp_unit="K"
cm.rho(25.0)                           # 标量快速路径
cm.prop("density", 25.0)               # 支持 density/specific_heat/enthalpy/... 别名
```

所有浓度参数统一使用 **0–1 小数分数**（`0.5` 表示 50%）。`props` / `state` / `fb_props` / `phase` / `derived` 只接受标量输入，传数组会抛出清晰的 `InvalidInputError`；数组/批量查询（`np.ndarray` 输入、`prop()`、`CompiledMixture.evaluate()`/`to_dict()`）需要安装 `egasp[array]`。`dataset="sr1"` 仅在 Python 库 API 中提供；CLI 与 Excel/WPS 加载项固定使用 TP5。完整接口见 [API 参考](docs/api_reference.md)，精度边界见 [精度包线](docs/accuracy.md)。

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
| [表格版构建验收](docs/spreadsheet_build.md) | 嵌入包准备、桥接构建、宿主探针与安装包验收 |
| [发布流程](docs/release.md) | 候选草稿、双宿主验收、正式发布与失败恢复 |

## 数据范围与口径

- 内嵌连续系数模型，覆盖 0–100 vol%、-50–125 °C。
- 质量↔体积统一用 20 °C 端点密度公式；`h`/`s` 的显热积分起点为 25 °C（见模型 metadata 的 `h_reference_c` / `s_reference_c`），但叠加了随浓度变化的非零绝对基准 `h0`/`s0`，因此 25 °C 处通常不为 0，同一浓度下取差值才有物理意义。
