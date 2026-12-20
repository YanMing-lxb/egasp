# Python API 参考

本页适用于通过 `import egasp` 调用物性的 Python 程序。Excel / WPS 的 `EGASP(...)` 是工作表公式，参数和返回值见[表格公式参考](spreadsheet_functions.md)。命令行用法见[快速入门](quickstart.md)。

## 唯一公共 API：`Mixture` / `State`

egasp 0.3.5 起公开面收敛为固定浓度句柄 `Mixture` 与单工况状态 `State`；不存在 `EGASP`、`compile_mixture`、`CompiledMixture`、`TP5Runtime`、`prop()`/`props()`/`fb_props()`、`temperature_from_h` 等旧入口或兼容层。

### 固定浓度句柄

```python
import numpy as np
from egasp import Mixture, PROPERTY_NAMES

mix = Mixture(0.5)                       # 体积分数 50%，数据集 tp5，温度单位 C（默认）
mix = Mixture(0.5, temp_unit="K")        # 开尔文
mix = Mixture(0.5272704841435676, fraction_type="mass")
mix = Mixture(0.5, dataset="sr1")        # SR-1 仅 Python 库 API 提供

mix.volume_fraction, mix.mass_fraction
mix.phase_limits                         # (冰点, 沸点)，当前温度单位
mix.valid_range                          # 有效温度区间 = 覆盖范围 ∩ 相区
mix.temperature_domain                   # 模型数据域温度上下界
mix.dataset, mix.model_version, mix.temp_unit
```

`dataset` 仅接受 `"tp5"`（EGW-TP5 0.1.17，0–100 vol%，-50–125 °C）或 `"sr1"`（EGW-SR1 0.1.6，六物性覆盖 10–90 vol%，-35–125 °C）。

### 六物性求值

```python
PROPERTY_NAMES                 # ("rho", "cp", "h", "k", "mu", "s")
mix.prop("rho", 25.0)          # 标量返回 float（纯 Python 快路径）
mix.prop("rho", np.array([0.0, 25.0, 50.0]))   # 数组返回同形状 ndarray
rows = mix.evaluate(25.0)      # 标量返回 (6,) ndarray
rows = mix.evaluate(temps)     # 数组返回 (6, *temps.shape) C 连续 ndarray
subset = mix.evaluate(temps, names=("rho", "cp"))  # 子集返回 (len(names), *temps.shape)
# rows[0]=rho, rows[1]=cp, rows[2]=h, rows[3]=k, rows[4]=mu, rows[5]=s
mix.in_range(temps)            # 布尔数组：温度是否在 valid_range 内
```

也导出索引常量 `RHO, CP, H, K, MU, S = 0..5`、不可变 `PROPERTY_INDEX` 与 `PROPERTY_UNITS`（各物性 SI 单位）。`prop()` 只接受规范名 `rho/cp/h/k/mu/s`，不接受 `density` 等旧别名。

### 统一状态查询与坐标反解

```python
state = mix.state(T=25.0)      # 也可 mix.state(h=..., s=...)
state.temperature              # 当前单位
state.rho, state.cp, state.h, state.k, state.mu, state.s
state.props                    # 六物性元组，顺序同 PROPERTY_NAMES
state.derived()                # {"nu", "alpha", "pr"}
state.freezing, state.boiling  # 当前温度单位

mix.temperature(h=state.h)     # 比焓 -> 温度（标量/数组）
mix.temperature(s=state.s)     # 比熵 -> 温度（标量/数组）
mix.phase(120.0)               # "single_phase" / "phase_invalid" / "outside_domain"
mix.freezing_point, mix.boiling_point   # 物理相界（当前温度单位）
mix.reference_pressure_kpa     # 模型参考压力（常压 101.325 kPa）
mix.metadata                   # 不可变模型元数据（不含系数，防与当前数据包混淆）
```

`state()` 必须且只能指定 `T`、`h`、`s` 之一。`temperature()` 必须且只能指定 `h` 或 `s` 之一，支持标量与数组（形状保持），标量内部带热启动缓存。`h`/`s` 使用绝对参考态（25 °C 非零基准），同浓度下取差值获得显热增量/熵变。

### 有效域与异常口径

- `valid_range = 数据源覆盖范围 ∩ 相区`；`evaluate` / `prop` / `state` / `temperature` 要求温度/坐标在 `valid_range` 或其对应值域内。
- 超出有效域统一抛 `PropertyOutOfRangeError`，不再返回 `NaN` 或静默钳位；数组输入中任一元素无效即抛错。
- 非有限数值、非法类型、错误单位/口径/物性名、`state()`/`temperature()` 参数个数不合法统一抛 `InvalidInputError`。
- 内嵌模型顺序/版本/参考态/浓度换算契约不符抛 `RuntimeDataError`。
- `phase(T)` 不抛范围异常，显式返回 `single_phase`、`phase_invalid` 或 `outside_domain`。

### 依赖与性能

核心标量路径不依赖 numpy，`import egasp` 不加载 numpy/rich/内嵌模型。数组与批量接口需要 numpy（`uv add "egasp[array]"`）。`evaluate` 支持 `names=` 子集求值，子集只计算被请求物性的基函数并返回 C 连续数组；六物性行顺序与内嵌数据契约在加载时严格比对。

## 物性单位

| 名称 | 物性 | 单位 |
|---|---|---|
| `rho` | 密度 | kg/m³ |
| `cp` | 比热容 | J/(kg·K) |
| `h` | 总表焓（25 °C 非零基准 + 显热积分） | J/kg |
| `k` | 导热系数 | W/(m·K) |
| `mu` | 动力黏度 | Pa·s |
| `s` | 总表熵（25 °C 非零基准 + cp/T 积分） | J/(kg·K) |

## 异常体系

所有库级异常继承 `EGASPError`，带机器可读 `code` 属性：

| 异常 | `code` | 触发场景 |
|---|---|---|
| `PropertyOutOfRangeError` | `out_of_range` | 温度、浓度或 h/s 超出有效域/覆盖域 |
| `InvalidInputError` | `invalid_input` | NaN/Inf、未知物性或枚举、非法类型、参数个数冲突 |
| `RuntimeDataError` | `runtime_data` | 内嵌模型损坏、缺失或契约不符 |

## 命令行 JSON 契约

`egasp --format json ...` 只向 stdout 输出纯 JSON；顶层字段为 `schema_version`（当前为 `2`）、`dataset`、`query`、`units`、`results`。每条记录字段固定为 `temperature, phase, mass, volume, freezing, boiling, rho, cp, h, k, mu, s`（六物性顺序同 `PROPERTY_NAMES`）；相态无效（仍在数据温度域内但超出相区）时相界与浓度换算保留，六物性为 `null`；超出数据域走错误输出。命令行省略温度时默认 25 °C（K 模式 298.15 K）。

出错时 stdout 为空：`--format json` 向 stderr 输出 `{"error":{"code","message"}}`。退出码：`0` 成功、`1` 输入/范围等用户错误、`2` 命令行用法错误、`3` 内部错误、`130` 中断。

精度包线、独立参考对照与已知薄弱角见[精度包线文档](accuracy.md)。