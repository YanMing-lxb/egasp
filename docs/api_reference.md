# Python API 参考

本页适用于通过 `import egasp` 调用物性的 Python 程序。Excel / WPS 的 `EGASP(...)` 是工作表公式，参数和返回值见[表格公式参考](spreadsheet_functions.md)。命令行用法见[快速入门](quickstart.md)。

## 唯一公共契约：`Mixture` / `State` / `Property` / `PhaseStatus`

egasp 0.3.5 起公开面收敛为四个核心概念：

- `Mixture`：固定浓度与温度单位的求值句柄；
- `State`：单工况完整物性快照；
- `Property`：六物性名枚举，声明顺序即数组/`State`/JSON 的规范行序；
- `PhaseStatus`：温度点相对于模型域与单相有效域的状态枚举。

不存在 `EGASP`、`compile_mixture`、`CompiledMixture`、`TP5Runtime`、`prop()`/`props()`、`fb_props()`、`phase()`、`in_range()`、`evaluate()`、`temp_unit`、`phase_limits`、`temperature_domain`、顶层短常量 `RHO/CP/K/MU/H/S` 等旧入口或兼容层。

### 固定浓度句柄

```python
import numpy as np
from egasp import Mixture, PROPERTY_NAMES, PhaseStatus, Property, State

mix = Mixture(0.5)                          # 体积分数 50%，tp5，温度单位 C（默认）
mix = Mixture(0.5, temperature_unit="K")    # 开尔文
mix = Mixture(0.5272704841435676, fraction_type="mass")
mix = Mixture(0.5, dataset="sr1")           # SR-1 仅 Python 库 API 提供

mix.volume_fraction, mix.mass_fraction
mix.freezing_point, mix.boiling_point       # 物理冰点 / 沸点（当前温度单位）
mix.valid_range                             # 有效温区 = 模型域 ∩ 相界 ∩ 六物性覆盖
mix.model_temperature_range                 # 模型数据域温度上下界
mix.dataset, mix.model_version, mix.temperature_unit
mix.metadata, mix.reference_pressure_kpa
```

`dataset` 仅接受 `"tp5"`（EGW-TP5 0.1.17，0–100 vol%，-50–125 °C）或 `"sr1"`（EGW-SR1 0.1.6，六物性覆盖 10–90 vol%，-35–125 °C）。

### 六物性规范顺序与枚举

```python
PROPERTY_NAMES   # ("rho", "cp", "k", "mu", "h", "s")
Property.RHO.value, Property.RHO.row  # "rho", 0
# 行序：0=rho, 1=cp, 2=k, 3=mu, 4=h, 5=s
```

`PROPERTY_INDEX` 与 `PROPERTY_UNITS` 均为只读映射；`Property` 为 `StrEnum`。物性名只接受规范名 `rho/cp/k/mu/h/s`，不接受 `density` 等旧别名。

### 六物性求值

```python
mix.property("rho", 25.0)                         # 标量返回 float（纯 Python 快路径）
mix.property("k", np.array([0.0, 25.0, 50.0]))    # 数组返回同形状 ndarray
rows = mix.properties(25.0)                       # 标量返回 (6,) ndarray
rows = mix.properties(temps)                      # 数组返回 (6, *temps.shape) C 连续 ndarray
subset = mix.properties(temps, names=("rho", "cp"))  # (len(names), *temps.shape)
# rows[0]=rho, rows[1]=cp, rows[2]=k, rows[3]=mu, rows[4]=h, rows[5]=s
```

`properties()` 需要 numpy（`uv add "egasp[array]"`）；`property()` 的标量分支与 `state()` 只依赖标准库。

### 统一状态查询与坐标反解

```python
state = mix.state(T=25.0)        # 也可 mix.state(h=..., s=...)
state.temperature                # 当前单位
state.temperature_unit           # "C" / "K"
state.valid_min, state.valid_max # 当前浓度下的有效温区（当前单位）
state.phase_status               # PhaseStatus.SINGLE_PHASE
state.rho, state.cp, state.k, state.mu, state.h, state.s
state.values                     # (rho, cp, k, mu, h, s)
state.derived()                  # {"nu", "alpha", "pr"}
state.to_dict()

mix.temperature(h=state.h)       # 比焓 -> 温度（标量/数组）
mix.temperature(s=state.s)       # 比熵 -> 温度（标量/数组）
mix.phase_status(120.0)          # PhaseStatus.SINGLE_PHASE / PHASE_INVALID / OUTSIDE_DOMAIN
mix.phase_status(np.array([...]))  # object ndarray of PhaseStatus
mix.in_valid_range(temps)        # bool 或布尔 ndarray
```

`State` 字段固定为：`dataset, model_version, temperature_unit, temperature, mass_fraction, volume_fraction, valid_min, valid_max, phase_status, rho, cp, k, mu, h, s`。`State` 不重复存放物理冰点/沸点，避免与有效域边界混淆；物理相界请读取 `Mixture.freezing_point` / `boiling_point`。

`state()` 必须且只能指定 `T`、`h`、`s` 之一；`temperature()` 必须且只能指定 `h` 或 `s` 之一，支持标量与数组（形状保持）。反解在 egasp 内部使用惰性单调锚点 + 区间定位 + safeguarded Newton，以现有 `h(T)/s(T)/cp` 曲面为唯一权威；`h`/`s` 使用绝对参考态（25 °C 非零基准），同浓度下取差值获得显热增量/熵变。

### 有效域与异常口径

- `model_temperature_range` 是模型数据域；`freezing_point` / `boiling_point` 是物理相界；`valid_range = 模型域 ∩ 相界 ∩ 六物性覆盖`，是当前浓度下可查询的可用单相温区。
- `property()` / `properties()` / `state()` / `temperature()` 要求温度或 h/s 在 `valid_range` 或其对应值域内；域外统一抛 `PropertyOutOfRangeError`，不返回 NaN、不静默钳位；数组输入中任一元素无效即抛错。
- 非有限数值、非法类型、错误单位/口径/物性名、`state()`/`temperature()` 参数个数不合法统一抛 `InvalidInputError`。
- 内嵌模型顺序/版本/参考态/浓度换算契约不符抛 `RuntimeDataError`。
- `phase_status(T)` 不抛范围异常，显式返回 `PhaseStatus.SINGLE_PHASE`、`PHASE_INVALID` 或 `OUTSIDE_DOMAIN`；`in_valid_range(T)` 与 `phase_status(T) is PhaseStatus.SINGLE_PHASE` 一致。

### 依赖、性能与精度

`import egasp` 不加载 numpy、rich 或内嵌模型。标量单物性 `property()` 与 `state()` 不依赖 numpy；`properties()`、数组 `property()` 与数组 `temperature()` 需要 numpy（`uv add "egasp[array]"`）。

可重复基准与精度验收：

```powershell
uv run --locked python tools/benchmark_api.py
uv run --locked python tools/benchmark_api.py --old-src <旧版 src 目录>
```

固定环境（Windows、Python 3.15.2、numpy 2.5.5）实测：`Mixture` 构造约 4.8 µs；标量 5 物性 `properties(25.0, names=("rho","cp","k","mu","h"))` 约 3.8 µs；数组 5 物性 n=24 约 23.5 µs、n=496 约 36.6 µs；标量 `temperature(h)` 热启动约 3.5 µs；数组反解 n=24 约 35.8 µs；1 点数组反解约 4.6 µs（约为标量路径 1.30 倍）。精度验收：六物性全网格与旧实现对照最大值域相对差 ≤1e-12，反解与旧实现最大温度误差 ≤1e-9 K，Newton 温度等效残差 ≤1e-11 K。

## 物性单位

| 名称 | 物性 | 单位 |
|---|---|---|
| `rho` | 密度 | kg/m³ |
| `cp` | 比热容 | J/(kg·K) |
| `k` | 导热系数 | W/(m·K) |
| `mu` | 动力黏度 | Pa·s |
| `h` | 总表焓（25 °C 非零基准 + 显热积分） | J/kg |
| `s` | 总表熵（25 °C 非零基准 + cp/T 积分） | J/(kg·K) |

## 异常体系

所有库级异常继承 `EGASPError`，带机器可读 `code` 属性：

| 异常 | `code` | 触发场景 |
|---|---|---|
| `PropertyOutOfRangeError` | `out_of_range` | 温度、浓度或 h/s 超出有效域/覆盖域 |
| `InvalidInputError` | `invalid_input` | NaN/Inf、未知物性或枚举、非法类型、参数个数冲突 |
| `RuntimeDataError` | `runtime_data` | 内嵌模型损坏、缺失或契约不符 |

## 命令行 JSON 契约

`egasp --format json ...` 只向 stdout 输出纯 JSON；顶层字段为 `schema_version`（保持为 `2`）、`dataset`、`query`、`units`、`results`。每条记录字段固定且按序为：

`temperature, phase_status, mass, volume, valid_min, valid_max, freezing_point, boiling_point, rho, cp, k, mu, h, s`

其中 `rho, cp, k, mu, h, s` 与 `PROPERTY_NAMES` 一致；`valid_min/valid_max` 是有效温区，`freezing_point/boiling_point` 是物理相界，均随 `-u C/K` 切换单位。相态无效（仍在数据温度域内但超出相区/覆盖）时相界、有效域与浓度换算保留，六物性为 `null`；超出数据温度域走错误输出。命令行省略温度时默认 25 °C（K 模式 298.15 K）。

出错时 stdout 为空：`--format json` 向 stderr 输出 `{"error":{"code","message"}}`。退出码：`0` 成功、`1` 输入/范围等用户错误、`2` 命令行用法错误、`3` 内部错误、`130` 中断。

## STAR-CCM+ 物性表导出子命令

`egasp starccm [VOLUME_FRACTION] [-o CSV]`（别名 `egasp ccm`）是独立于上述查询路径的 CLI 子命令：按体积分数（0–1 小数，省略默认 0.5）导出 STAR-CCM+ `Table(T)` 物性表 CSV，列为 `T_K,rho,cp,k,mu`（开尔文与 SI 单位），温度网格为覆盖该浓度 `valid_range` 的均匀笛卡尔网格（步长 ≤ 0.25 K，支持 Cubic Interpolation）。默认输出文件名为 `egw<体积百分比>.csv`（如 `egw50.csv`）；导出成功后默认打印「STAR-CCM+ 设置」教程。该子命令只依赖 Python 标准库，不改变既有查询与 JSON 输出契约。详见 [STAR-CCM+ 物性表导出](starccm.md)。

精度包线、独立参考对照与已知薄弱角见[精度包线文档](accuracy.md)。