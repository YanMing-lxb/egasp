# Python API 参考

本页适用于通过 `import egasp` 调用物性的 Python 程序。Excel / WPS 的 `EGASP(...)` 是工作表公式，参数和返回值见[表格公式参考](spreadsheet_functions.md)。命令行用法见[快速入门](quickstart.md)。

## 数据覆盖与依赖

使用内嵌连续系数模型求值：默认 `dataset="tp5"`（EGW-TP5 0.1.16，覆盖 0–100 vol%、-50–125 °C），可选 `dataset="sr1"`（EGW-SR1 0.1.5，六物性覆盖 10–90 vol%、-35–125 °C 的源表覆盖区；相界与浓度换算覆盖 0–100 vol%）。**`dataset="sr1"` 仅在 Python 库 API 中提供**；CLI 与 Excel/WPS 加载项固定使用 TP5。固定浓度视图与全量查询使用同一套 `property_names = ("rho", "mu", "cp", "k", "h", "s")` 与按名取物性接口。

核心包仅依赖 Python 标准库；标量查询不导入 numpy。数组查询、`CompiledMixture.evaluate()` 与批量接口需要 numpy，请安装可选依赖 `uv add "egasp[array]"`；缺少 numpy 时会抛出清晰的导入错误。`import egasp` 走轻量路径，不预加载 numpy、rich 或内嵌模型模块。

## 选择入口

| 需要计算什么 | 使用 |
|---|---|
| 只需单个物性的标量值（不经过列表/元组） | `prop(temp, conc, key, query_type=...)` 或 `compile_mixture(vol).prop(key, T)`（标量返回 `float`） |
| 固定体积浓度下的密度、黏度、比热容、导热系数、焓、熵值 | `compile_mixture(volume_fraction, dataset=..., temp_unit=...)` 后按 `property_names` 取 |
| 给定温度与质量分数或体积分数，一次查询全部结果 | `EGASP(dataset).props(...)` 或模块级 `props(...)`，返回 `PropsResult` 命名元组 |
| 需要命名结果对象（含相态、浓度换算） | `state(temp, query_type, conc)` / `EGASP.state()` 返回 `State` |
| 只查相态或派生量 | `phase(...)` 返回 `"single_phase"` / `"phase_invalid"`；`derived(...)` 返回 `nu/alpha/pr`；`State.derived()` 复用已查结果 |
| 只查冰点、沸点，或换算质量分数与体积分数 | `fb_props(query, query_type, temp_unit=...)`，返回 `FBPropsResult` 命名元组 |
| 批量读取任意浓度/温度网格的六物性、相界与转换 | `TP5Runtime()` / `SR1Runtime()` |

所有浓度参数统一使用 **0–1 小数分数**（`0.5` 表示 50%）；体积浓度范围 0–1，温度范围 -50–125 °C。**上层入口**（`EGASP` / `props` / `compile_mixture`）越界抛 `PropertyOutOfRangeError`、NaN/Inf 抛 `InvalidInputError`；**原始适配器**（`TP5Runtime` / `SR1Runtime`）越界同样抛 `PropertyOutOfRangeError`（继承 `ValueError`），NaN/Inf 仍抛 `InvalidInputError`。相态无效（冻结或沸腾）或表外节点返回 `NaN`。`props` / `state` / `fb_props` / `phase` / `derived` 只接受标量温度/浓度，数组会抛 `InvalidInputError`；数组输入请使用 `prop()`、`CompiledMixture.evaluate()` 或 `CompiledMixture.to_dict()`。

## 固定浓度求值

`compile_mixture(volume_fraction, dataset="tp5", *, temp_unit="C")` 接受 0–1 的体积分数，返回 `CompiledMixture`；相同数据源、体积分数与温度单位命中 LRU 缓存；求值直接调用内嵌连续系数模型，不再经过离散浓度/温度节点插值。`temp_unit` 为 `"C"`（默认）或 `"K"`，决定 `T` 参数的解释单位。标量温度走纯 Python 标量快速路径（无 numpy 也可用），数组温度才需要 numpy。`compile_tp5_mixture()` / `compile_sr1_mixture()` 是数据源快捷入口（同样接受 `temp_unit=`）；SR-1 仅在 Python 库 API 中提供。

```python
import numpy as np
from egasp import compile_tp5_mixture, prop

tp5 = compile_tp5_mixture(0.5)  # 体积浓度 50%

rho_scalar = tp5.rho(25.0)  # float，标量快速路径
rho_module = prop(25.0, 0.5, "rho")  # 等价模块级入口（标量返回 float）
temps = np.array([0.0, 25.0, 50.0])
rho_arr = tp5.rho(temps)  # 一维数组
```

| 成员 | 输入与返回 |
|---|---|
| `dataset` / `temp_unit` | 规范化后的数据源（`"tp5"` / `"sr1"`）与温度单位（`"C"` / `"K"`） |
| `property_names` | `("rho", "mu", "cp", "k", "h", "s")` |
| `prop(name, T)` | 标量 `T` 返回 `float`；数组返回同形状 ndarray；未知物性抛 `InvalidInputError`；支持别名 `density`/`specific_heat`/`enthalpy`/`thermal_conductivity`/`viscosity`/`entropy` |
| `to_dict(T)` | 标量 `T` 返回六物性 `dict[str, float]`；数组返回按物性名映射的 ndarray 字典 |
| `evaluate(T)` | 返回形状 `(6, *T.shape)` 的 ndarray（标量为 `(6,)`，一维为 `(6, N)`）；顺序按 `property_names`；温度超出 -50–125 °C 抛 `PropertyOutOfRangeError`，NaN/Inf 抛 `InvalidInputError` |
| `rho(T)`、`mu(T)`、`cp(T)`、`k(T)`、`h(T)`、`s(T)` | 标量返回 `float`，数组返回同形状数组；`T` 按 `temp_unit` 解释 |

标量无效工况（冻结/沸腾或超出覆盖范围）返回 `NaN`；数组结果对应位置为 `NaN`。

物性与单位：

| 名称 | 物性 | 单位 |
|---|---|---|
| `rho` | 密度 | kg/m³ |
| `mu` | 动力黏度 | Pa·s |
| `cp` | 比热容 | J/(kg·K) |
| `k` | 导热系数 | W/(m·K) |
| `h` | 总表焓：25 °C 处的非零绝对基准 h0（随浓度变化）加 cp 解析积分（\(h=h_0+\int_{25}^{T}c_p\,dT\)） | J/kg |
| `s` | 总表熵值：25 °C 处的非零绝对基准 s0（随浓度变化）加 cp/T 解析积分（\(s=s_0+\int_{25}^{T}c_p/T\,dT\)） | J/(kg·K) |

> `h_reference_c` / `s_reference_c` = 25 °C 表示显热积分的下限，不是零点：25 °C 处 `h=h0(w)`、`s=s0(w)` 不为 0（例如 50 vol% 时 `h=−187512.96 J/kg`、`s=−289.32 J/(kg·K)`）。需要显热增量或熵变时，应在同一浓度下取差值 `h(T)−h(25 °C)`、`s(T)−s(25 °C)`。

## 全量查询

```python
from egasp import EGASP, fb_props, phase, prop, props, state, derived

result = props(25.0, "volume", 0.5)   # PropsResult 十字段 NamedTuple（推荐按名访问；支持 res[4] 与全字段解包）
result.rho, result.mass, result[4]    # 1064.73 kg/m³，质量分数 ≈ 0.5273
mass, volume, freezing, boiling, rho, cp, k, mu, h, s = result
fb = fb_props(0.5, "volume")          # FBPropsResult(mass, volume, freezing, boiling)
rho_one = prop(25.0, 0.5, "rho", dataset="tp5")
rho_mass = prop(25.0, 0.5272704841435676, "rho", query_type="mass")

st = state(25.0, "volume", 0.5)       # State 数据类（frozen）
st.phase                              # "single_phase" / "phase_invalid"
st["rho"], st.props, st.as_dict()     # 下标、六物性元组、字典
st.derived()                          # {"nu": ..., "alpha": ..., "pr": ...}
derived(25.0, "volume", 0.5)          # 同上；相态无效时三项为 NaN
phase(120.0, "volume", 0.5)           # "phase_invalid"（超过沸点）
```

`props()` 返回 `PropsResult`，字段顺序固定为 `(mass, volume, freezing, boiling, rho, cp, k, mu, h, s)`，同时支持属性名访问；`fb_props()` 返回 `FBPropsResult`（字段 `mass, volume, freezing, boiling`），`temp_unit="K"` 时只把冰点/沸点换算为开尔文。`prop()` 物性代码接受 `rho/cp/h/k/mu/s` 及别名 `density/specific_heat/enthalpy/thermal_conductivity/viscosity/entropy`；`query_type` 为关键字参数，取 `"volume"`（默认）或 `"mass"`（也可写 `v`/`m`）。`temp_unit="K"` 时温度输入与冻/沸点输出都用开尔文。`fb_props()` 只做浓度换算与冻/沸点查询，不检查温度；无相界数据时冻/沸点返回 `None`。`State` 字段固定为 `(dataset, temperature_c, mass_fraction, volume_fraction, freezing_c, boiling_c, phase, rho, mu, cp, k, h, s)`，六物性顺序与 `property_names` 一致；SR1 的相界与浓度换算覆盖 0–100 vol%，六物性只在 10–90 vol% 有值，覆盖外返回 `NaN`；`derived()` / `State.derived()` 在相态无效时三项均为 `NaN`。`props` / `state` / `fb_props` / `phase` / `derived` 只接受标量温度与浓度，传数组/字符串/布尔会抛 `InvalidInputError`。

## 异常体系

所有库级异常继承 `EGASPError`，并带有机器可读的 `code` 属性：

| 异常 | `code` | 触发场景 |
|---|---|---|
| `PropertyOutOfRangeError` | `out_of_range` | 温度、浓度超出覆盖范围（同时继承 `ValueError` 兼容旧调用方） |
| `InvalidInputError` | `invalid_input` | NaN/Inf、未知物性/枚举、非标量输入或非法温度单位（同时继承 `ValueError`） |
| `RuntimeDataError` | `runtime_data` | 内嵌模型损坏、缺失或契约不符 |

## 命令行 JSON 契约

`egasp --format json ...` 只向 stdout 输出纯 JSON；顶层字段为 `schema_version`（当前为 `2`）、`dataset`、`query`（`concentration_type`/`concentration`/`temperature`/`unit`）、`units`、`results`。`results` 始终是数组；单温度时 `query.temperature` 为数值，多温度时为数组。每条记录字段固定为 `temperature, phase, mass, volume, freezing, boiling, rho, mu, cp, k, h, s`（六物性顺序与 `State`/`property_names` 一致）；数值不做十进制舍入（保留 IEEE-754 双精度原值），相态无效或超出覆盖范围时对应字段为 `null`。命令行省略温度时默认 25 °C（K 模式 298.15 K）。

出错时 stdout 为空：`--format json` 向 stderr 输出 `{"error":{"code","message"}}`（`code` 与异常 `code` 一致，命令行用法错误为 `usage_error`，内部错误为 `internal_error`，中断为 `interrupted`），其他模式输出可读文本。退出码：`0` 成功、`1` 输入/范围等用户错误、`2` 命令行用法错误（argparse）、`3` 内部错误、`130` 中断。交互模式启动时先选择温度单位（C/K）；无参数在非 TTY 环境会报错并退出而不是阻塞等待输入。

## 原始运行时适配层

```python
from egasp import SR1Runtime, TP5Runtime

rt = TP5Runtime()
rt.at(0.5, 25.0)  # 六物性 dict（含 s）；体积分数可为 0–1 任意值
rt.props_scalar(0.5, 25.0)  # 标量快路径，返回与 at 相同的 dict
rt.prop_scalar("rho", 0.5, 25.0)  # 单个物性标量快路径
rt.at_many(0.5, [0.0, 25.0, 50.0])  # 批量温度（需要 numpy）
rt.phase(0.0, 101.0)  # "phase_invalid"
rt.phase_limits(0.65)  # (freezing_c, boiling_c)
sr1 = SR1Runtime()  # 仅 Python 库 API；CLI 与 Excel 固定 TP5
```

`TP5Runtime` / `SR1Runtime` 定义在 `egasp.data.runtime_adapter`，分别适配内嵌在 `_egw_tp5.py` / `_egw_sr1.py` 中的系数模型（物性参数库只保留这两个模型文件），不读取外部数据包或环境变量；模型解码与契约校验失败时抛 `RuntimeDataError`。不提供 `quality()` / `quality_envelope()` / `property()` 等离散表接口；需要 `nu/alpha/Pr` 时用 `rho/mu/cp/k` 按定义现算，不进入主适配层契约。

异常：`InvalidInputError`（NaN/Inf、非法枚举）、`PropertyOutOfRangeError`（浓度或温度越界）、`RuntimeDataError`（内嵌模型损坏或契约不符）。`RuntimeAdapter.mass_fraction()` / `volume_fraction()` 对 NaN/Inf 抛 `InvalidInputError`，对超出 0–1 的分数输入抛 `ValueError`。

精度包线、独立参考对照与已知薄弱角见[精度包线文档](accuracy.md)。
