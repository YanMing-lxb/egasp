

# 乙二醇水溶液物性参数查询程序 | egasp (Ethylene Glycol Aqueous Solution Properties)

[![GitHub](https://img.shields.io/badge/Github-EGASP-000000.svg)](https://github.com/YanMing-lxb/egasp) [![License](https://img.shields.io/badge/license-GPL-3.0-or-later-aff)](https://www.gnu.org/licenses/gpl-3.0.html) ![OS](https://img.shields.io/badge/OS-Linux%2C%20Win%2C%20Mac-pink.svg) [![GitHub release](https://img.shields.io/github/release/YanMing-lxb/egasp.svg?color=blueviolet&label=version&style=popout)](https://github.com/YanMing-lxb/egasp/releases/latest) [![Last Commit](https://img.shields.io/github/last-commit/YanMing-lxb/egasp)](https://github.com/YanMing-lxb/egasp/zipball/master) [![Issues](https://img.shields.io/github/issues/YanMing-lxb/egasp)](https://github.com/YanMing-lxb/egasp/issues) [![PyPI version](https://img.shields.io/pypi/v/egasp.svg)](https://pypi.python.org/pypi/egasp/) [![PyPI Downloads](https://img.shields.io/pypi/dm/egasp.svg?label=PyPI%20downloads)](https://pypi.org/project/egasp/) ![GitHub repo size](https://img.shields.io/github/repo-size/YanMing-lxb/egasp)

## 安装

官方版本 egasp 发布在 [PyPI](https://pypi.org/project/egasp/) 上，并且可以通过 pip 包管理器从 PyPI 镜像轻松安装。

请注意，您必须使用 Python 3 版本 pip：

```
pip3 install egasp
```

Windows 用户也可通过 winget 安装便携版（PackageIdentifier `YanMing-lxb.EGASP`）：

```
winget install --id YanMing-lxb.EGASP
```

## v0.3.0 新 API 快速上手

> EGASP 在 v0.3.0 引入了全新的高性能物性内核 — `compile_mixture()` + `CompiledEGMixture`，面向热网络求解器、批量数组计算等场景。legacy API（`prop()` / `props()`）数值兼容 100% 委托新内核。

### 批量数组求值（推荐）

```python
import numpy as np
from egasp import compile_mixture

# 一次性编译固定浓度的物性表（LRU 缓存，重复调用零开销）
cm = compile_mixture(0.5)   # 体积浓度 50%

# 5000 温度点一次拿到五属性 → (5, 5000)，0.26 ms 完成
temps = np.linspace(-30, 120, 5000)
rho, cp, h, k, mu = cm.evaluate(temps)

# 单属性快捷方法（各自独立有效域）
rho_arr = cm.rho(temps)
mu_arr  = cm.mu(temps)      # 单位 Pa·s

# 焓值反解（h → T）
T_back = cm.temperature_from_h(191045.0)   # ≈ 25.0°C

# 开尔文查询（数值求解器常用）— 编译期烘焙偏移，热路径零额外开销
cm_k = compile_mixture(0.5, temp_unit="K")
rho_k = cm_k.rho(298.15)                    # 25°C = 298.15 K
T_from_h = cm_k.temperature_from_h(191045.0)  # ≈ 298.15 K

# 热网络求解器：预分配 + 原地写入
ws = cm.make_workspace(n_edges=5000)
for iteration in range(10000):
    cm.update_into(T_iter, ws)   # ws.rho / ws.h / ... 原地更新
```

### Legacy API 兼容

```python
import egasp

eg = egasp.EGASP()
rho = eg.prop(25.0, 0.5, "rho")          # 完全委托新内核
rho_arr = eg.prop(np.array([20, 30, 40]), 0.5, "rho")
mass, vol, freez, boil, rho, cp, k, mu, h = eg.props(25.0, "volume", 0.5)
# legacy vs compiled max rel diff ≤ 4.5e-16
```

### 异常处理

新内核在数据缺失 / 超范围 / NaN 时 **raise 明确异常**（不再 `sys.exit` 或返回 None）：

```python
try:
    cm = compile_mixture(0.05)          # 浓度越界
except egasp.PropertyOutOfRangeError as e:
    print(f"浓度 {e.query} 超出 [{e.lo}, {e.hi}]")

try:
    cm.evaluate(np.nan)
except egasp.InvalidInputError:
    print("温度含 NaN")
```

### 性能

| 场景 | 耗时 |
|---|---|
| `import egasp` | **< 10 ms** |
| `compile_mixture(0.5)` 首次 | ~2-5 ms |
| `compile_mixture(0.5)` 再次（LRU） | < 1 μs |
| `evaluate(5000 温度点)` × 100 次 | **0.26 ms avg** |

> 完整 API 参考见 [docs/api_reference.md](docs/api_reference.md)；重构技术细节见 [docs/refactoring_report.md](docs/refactoring_report.md)。

## 命令行使用

### 基本用法

#### 1. 单温度查询

```bash
# 查询体积浓度 50%，温度 25°C 时的物性参数
egasp 25

# 指定浓度查询
egasp -qt mass -qv 0.5 25
```

#### 2. 多温度查询

```bash
# 一次性查询多个温度值
egasp -qt volume -qv 0.5 20 30 40 50
```

#### 3. 开尔文单位与机器可读输出

```bash
# 温度按开尔文输入（298.15 K = 25°C），冰点/沸点同步以 K 输出
egasp -u K 25

# JSON 结构化输出，便于脚本/管道解析
egasp --format json 25
```

#### 4. 参数说明

| 参数 | 说明 | 默认值 |
|-----|------|--------|
| `-qt`, `--query-type` | 浓度类型：`volume`/`v` 体积浓度（默认）/ `mass`/`m` 质量浓度 | `volume` |
| `-qv`, `--query-value` | 浓度值（**小数分数** 0.1~0.9，0.5 即 50%） | `0.5` |
| `-u`, `--unit` | 温度单位：`C` 摄氏度（默认）/ `K` 开尔文，大小写不敏感；冰点/沸点随单位切换 | `C` |
| `--format` | 输出格式：`table` 终端表格 / `json` 结构化数据，便于脚本解析 | `table` |
| `--verbose`, `-v` | 输出 DEBUG/INFO 详细日志 | 关闭 |
| `--excel` | 转入 Excel/WPS 子进程旁路，旁路参数见该模式下 `-h` | 关闭 |
| `--version`, `-V` | 打印版本号并退出 | - |
| `query_temp` | 查询温度，可传多个；单温度出双栏表，多温度出多温度表（°C -35~125，K 模式 238.15~398.15） | - |

#### 5. 交互式模式

不带参数直接运行可进入交互式输入模式：

```bash
egasp
```

#### 6. 查看帮助

```bash
egasp -h
```

#### 7. 查看版本

```bash
egasp --version   # 或 egasp -V
```

## Excel/WPS 加载项

Windows x64 表格安装包采用 VBA 加载项和 CFFI 桥接 DLL，与 Python API 共用数值内核。装好后可在工作簿中使用 `=EG_RHO("volume",50%,25)`。构建方法、实测宿主范围和发布验收见 [Excel / WPS 加载项构建与验收](docs/spreadsheet_prototype.md)。

### 旧版 VBA 加载项

egasp 附带一个纯 VBA 的 Excel/WPS 加载项（源码位于 `excel_addin/`），在单元格内通过
`EG_*` 自定义函数调用本地 `egasp.exe` 查询物性；不依赖 Office.js / Web Add-in 运行时。

### 构建加载项与完整应用包

1. 安装开发依赖：

   ```bash
   uv sync --locked --dev
   ```

2. 构建纯 VBA 加载项（复制 `.bas` / `.xml`；本机装有 Excel + pywin32 时可自动生成 `.xlam`）：

   ```bash
   make excel-addin
   ```

3. 构建 onedir 二进制，再汇总打成完整应用 7z：

   ```bash
   make build
   make app-builder
   ```

4. 解压 `dist/egasp-v*/` 后运行 `configure_egasp_env.bat` 配置环境变量，再按
   `excel_addin/README.md` 在 Excel/WPS 中按顺序导入 VBA 模块。


## 升级

```
pip3 install --upgrade egasp
```

winget 安装的便携版：

```
winget upgrade --id YanMing-lxb.EGASP
```

## Excel/WPS VBA 加载项使用说明

### 使用方法

#### 1. 使用功能区按钮

在 Excel 功能区中找到 `EGASP` 选项卡，包含以下功能：

- **初始化 EGASP**：配置 EGASP 环境与可执行文件路径
- **物性参数查询 / 函数向导**：按提示填写浓度、温度与物性参数
- **清除缓存**：清除计算缓存
- **缓存状态**：查看缓存使用情况
- **关于**：查看加载项版本信息

#### 2. 使用自定义函数

在 Excel 单元格中直接输入函数，例如：

```excel
=EG_RHO("volume", 0.5, 25)  // 获取体积浓度 50%、温度 25°C 时的密度
=EG_MU("mass", 0.3, 10)   // 获取质量浓度 30%、温度 10°C 时的粘度
=EG_CP("volume", 0.6, 30)  // 获取体积浓度 60%、温度 30°C 时的比热容
=EG_K("volume", 0.4, 50)  // 获取体积浓度 40%、温度 50°C 时的导热系数
=EG_H("volume", 0.5, 60)  // 获取体积浓度 50%、温度 60°C 时的焓值 (J/kg，相对值)
=EG_TF("mass", 0.7)  // 获取质量浓度 70% 时的冰点
=EG_TB("volume", 0.3)  // 获取体积浓度 30% 时的沸点
```

#### 3. 高级使用场景

##### 场景1：温度变化对物性的影响

```excel
// A列：温度值从-30到100，步长10
// B列：体积浓度50%时的密度变化
=EG_RHO("volume", 0.5, A2)

// C列：体积浓度50%时的粘度变化
=EG_MU("volume", 0.5, A2)
```

##### 场景2：浓度变化对冰点的影响

```excel
// A列：体积浓度从0.1到0.9，步长0.1
// B列：对应的冰点
=EG_TF("volume", A2)
```

##### 场景3：质量浓度与体积浓度转换

```excel
// A列：质量浓度
// B列：转换为体积浓度
=EG_VOL("mass", A2, 25)

// C列：转换回质量浓度（验证）
=EG_MASS("volume", B2, 25)
```

##### 场景4：综合热物性分析

```excel
// A列：温度
// B列：密度
=EG_RHO("volume", 0.5, A2)

// C列：比热容
=EG_CP("volume", 0.5, A2)

// D列：导热系数
=EG_K("volume", 0.5, A2)

// E列：粘度
=EG_MU("volume", 0.5, A2)

// F列：焓值（相对值，同一浓度下可直接取焓差算热量）
=EG_H("volume", 0.5, A2)
```

### 支持的函数

| 函数名 | 描述 | 参数 |
|-------|------|------|
| `EG_INITIALIZE` | 初始化 EGASP | 无 |
| `EG_PROPERTY` | 通用属性查询 | type, value, temp, prop |
| `EG_RHO` | 获取密度 | type, value, temp |
| `EG_MU` | 获取粘度 | type, value, temp |
| `EG_CP` | 获取比热容 | type, value, temp |
| `EG_K` | 获取导热系数 | type, value, temp |
| `EG_H` | 获取焓值 (J/kg，相对值，以各浓度参考温度为零点) | type, value, temp |
| `EG_TF` | 获取冰点 | type, value |
| `EG_TB` | 获取沸点 | type, value |
| `EG_MASS` | 计算质量浓度 | type, value, temp |
| `EG_VOL` | 计算体积浓度 | type, value, temp |
| `EG_CLEAR_CACHE` | 清除缓存 | 无 |
| `EG_TOGGLE_CACHE` | 切换缓存状态 | enabled |
| `EG_CACHE_STATUS` | 获取缓存状态 | 无 |

### 参数说明

- **type**：浓度类型，支持 `volume`（体积浓度）或 `mass`（质量浓度）
- **value**：浓度值，范围 0.1-0.9
- **temp**：温度值，单位 °C，范围 -35~125
- **prop**：物性参数名称，支持：
  - `rho` 或 `density`：密度
  - `mu` 或 `viscosity`：粘度
  - `cp` 或 `specific_heat`：比热容
  - `k` 或 `thermal_conductivity`：导热系数
  - `h` 或 `enthalpy`：焓值（相对值，J/kg，由比热容梯形法积分换算）
  - `freezing` 或 `freezing_point`：冰点
  - `boiling` 或 `boiling_point`：沸点
  - `mass` 或 `mass_concentration`：质量浓度
  - `volume` 或 `volume_concentration`：体积浓度

### 错误提示说明

- `#ERROR: 未找到EGASP可执行文件路径`：请先运行 EG_INITIALIZE 函数
- `#ERROR: 无效的浓度类型`：浓度类型必须是 volume 或 mass
- `#ERROR: 浓度值超出范围`：浓度值必须在 0.1-0.9 之间
- `#ERROR: 温度超出范围`：温度必须在 -35°C 到 125°C 之间
- `#ERROR: 无效的物性参数`：请检查物性参数名称是否正确

## 构建指南

### 本地开发环境

```bash
uv sync --locked --dev    # 安装运行 + 开发依赖（uv 管理 CPython 3.15）
```

### 二进制、加载项与完整应用包

```bash
make build        # PyInstaller onedir → dist/egasp/
make excel-addin  # 纯 VBA 加载项 → dist/excel_addin/
make app-builder  # 汇总打成 dist/egasp-v<version>.7z
make zip          # 便携 winget zip → egasp-<version>-windows-x64.zip
```

### Python 分发包

```bash
make whl          # 清理后 uv build，产出 dist/*.whl 与 dist/*.tar.gz
```

产物目录：

- `dist/egasp/`：onedir 二进制目录
- `dist/excel_addin/`：VBA 模块与 README（本机装有 Excel + pywin32 时含 `.xlam`）
- `dist/egasp-v<version>.7z`：完整应用压缩包
- `egasp-<version>-windows-x64.zip`：winget 便携安装源（顶层 `egasp/`，嵌套 `egasp/egasp.exe`）

## 性能优化

### 缓存机制

插件内置了高效的缓存系统，显著提高重复计算的性能：

- **缓存大小**：默认 1000 条记录
- **缓存命中**：相同参数的查询会直接返回缓存结果
- **缓存淘汰**：使用 FIFO 策略自动淘汰旧记录

### 性能统计

通过功能区中的 `性能统计` 按钮可以查看缓存状态和使用情况。

## 文档

| 文档 | 说明 |
|---|---|
| [API 参考](docs/api_reference.md) | `compile_mixture()` / `CompiledEGMixture` / `EGASP` 完整公开 API 参考 |
| [重构总结报告](docs/refactoring_report.md) | v0.3.0 单一内核重构 — 背景、方案、架构、性能、验收、踩坑 |
| [打包瘦身经验](docs/packaging_slimming.md) | PyInstaller 体积排查方法、分组排除清单、不可移除大块与验收门禁 |
| [CHANGELOG](CHANGELOG.md) | 版本更新日志 |

## 常见问题

### 1. EGASP 功能区不显示
- 检查宏是否启用
- 重启 Excel/WPS
- 按顺序重新导入 `EGASP_Cache.bas`、`EGASP_Module.bas`、`EGASP_Register.bas`、`EGASP_Ribbon.bas`

### 2. 函数返回 #NO_EXE_FOUND
- 运行 `设置` 按钮配置 EGASP 可执行文件路径
- 确保 `egasp.exe` 已正确安装

### 3. 函数返回 #EXEC_ERROR
- 检查输入参数是否正确
- 确保浓度和温度在有效范围内

### 4. Excel/WPS 崩溃或无响应
- 尝试清除缓存
- 检查 EGASP 可执行文件是否为最新版本
- 减少批量处理的数据量

## 未来计划

- [X] 打包成独立可执行程序
- [X] 支持 Excel/WPS 调用
- [X] 改进 Excel 加载项的计算速度（已通过缓存机制实现）
- [ ] 添加单位转换工具
- [ ] 支持更多物性参数

## 来源

https://www.glycolsales.com.au/dowtherm/dowtherm-sr-1/
