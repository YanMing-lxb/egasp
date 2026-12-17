# Python API 参考

本页适用于通过 `import egasp` 调用物性的 Python 程序。Excel / WPS 的 `EGASP(...)` 是工作表公式，参数和返回值见[表格公式参考](spreadsheet_functions.md)。命令行用法见[快速入门](quickstart.md)。

## 数据源选择

| 数据源 | 选择方式 | 说明 |
|---|---|---|
| `EGW-TP5`（默认） | `EGASP()`、`compile_tp5_mixture()`、`compile_mixture(..., "tp5")` | 内嵌连续系数模型，0–100 vol%，-50–125 °C |
| `EGW-SR1` | `EGASP(dataset="sr1")`、`compile_mixture(..., "sr1")` | 内嵌连续系数模型，逐物性覆盖约 10–90 vol%、-35–125 °C（温区随浓度与物性变化：例如 10 vol% 下 rho/cp/k/mu 约 0–101 °C、h/s 约 0–100 °C；50 vol% 下 rho/cp/k/mu 约 −35–107 °C、h/s 约 −34–107 °C；80 vol% 下 k 约 −30–125 °C、h/s 约 −34–123 °C）；覆盖外返回 NaN；冻/沸点锚点 96–100 vol% 无数据 |

两个数据源使用相同的 `property_names = ("rho", "mu", "cp", "k", "h", "s")` 与按名取物性接口。默认始终是 `tp5`。表格加载项 `EGASP.xlam` 固定使用 EGW-TP5，SR-1 仅通过 Python / CLI 的 `dataset="sr1"` 选择。

## 选择入口

| 需要计算什么 | 使用 |
|---|---|
| 固定体积浓度下的密度、黏度、比热容、导热系数、焓、熵值 | `compile_mixture(vol_pct, dataset="tp5")` 后按 `property_names` 取 |
| 给定温度与质量分数或体积分数，一次查询全部结果 | `EGASP().props(query_temp, query_type, query_value)` |
| 只查冰点、沸点，或换算质量分数与体积分数 | `fb_props(query, query_type, dataset="tp5")` |
| 批量读取任意浓度/温度网格的六物性、相界与转换 | `TP5Runtime()` 或 `SR1Runtime()` |

浓度参数有两个口径：`EGASP.prop()` / `props()` / `fb_props()` 用 **0–1 小数分数**（`0.5` 表示 50%）；`compile_mixture()` 用 **0–100 体积百分数**（`50.0` 表示 50%）。体积浓度范围 0–1（或 0–100），温度范围 -50–125 °C。**上层入口**（`EGASP` / `props` / `compile_mixture`）越界抛 `PropertyOutOfRangeError`、NaN/Inf 抛 `InvalidInputError`；**原始适配器**（`TP5Runtime` / `SR1Runtime`，见下文）有限越界抛裸 `ValueError`，NaN/Inf 仍抛 `InvalidInputError`。相态无效（冻结或沸腾）或表外节点返回 `NaN`。

## 固定浓度求值

`compile_mixture(vol_pct, dataset="tp5")` 接受 0–100 的体积百分数，返回 `CompiledMixture`；0–1 小数分数传入前需自行乘以 100，避免把 0.5 当成 0.5 vol%。相同 `(dataset, vol_pct)` 命中 LRU 缓存；求值直接调用内嵌连续系数模型，不再经过离散浓度/温度节点插值。

```python
import numpy as np
from egasp import compile_mixture, compile_tp5_mixture

tp5 = compile_tp5_mixture(50.0)  # 默认 TP5
sr1 = compile_mixture(50.0, "sr1")  # SR-1，同一套成员

values = dict(zip(tp5.property_names, tp5.evaluate(25.0)))
rho = values["rho"]  # TP5 1064.73 kg/m³
sr1_rho = dict(zip(sr1.property_names, sr1.evaluate(25.0)))["rho"]  # SR-1 1071.11 kg/m³
temps = np.array([0.0, 25.0, 50.0])
rho_arr = tp5.rho(temps)  # 一维数组
```

| 成员 | 输入与返回 |
|---|---|
| `dataset` | `"tp5"` 或 `"sr1"` |
| `property_names` | `("rho", "mu", "cp", "k", "h", "s")` |
| `evaluate(T)` | 标量返回 `(6,)`，一维数组返回 `(6, N)`；顺序按 `property_names`；温度超出 -50–125 °C 抛 `PropertyOutOfRangeError`，NaN/Inf 抛 `InvalidInputError` |
| `rho(T)`、`mu(T)`、`cp(T)`、`k(T)`、`h(T)`、`s(T)` | 标量返回 `float`，数组返回同长度数组 |

相态无效或超出数据源覆盖范围时对应物性返回 `NaN`。

物性与单位：

| 名称 | 物性 | 单位 |
|---|---|---|
| `rho` | 密度 | kg/m³ |
| `mu` | 动力黏度 | Pa·s |
| `cp` | 比热容 | J/(kg·K) |
| `k` | 导热系数 | W/(m·K) |
| `h` | 总表焓，以环境基准 T0=25 °C 的离线绝对基准 h0 为起点（叠显热积分与离线校正） | J/kg |
| `s` | 总表熵值，以环境基准 T0=25 °C 的离线绝对基准 s0 为起点 | J/(kg·K) |

## 全量查询

```python
from egasp import EGASP, props, fb_props

mass, volume, freezing, boiling, rho, cp, k, mu, h, s = props(25.0, "volume", 0.5)
mass, volume, freezing, boiling = fb_props(0.5, "volume")

eg_sr1 = EGASP(dataset="sr1")
sr1_result = eg_sr1.props(25.0, "volume", 0.5)
```

`props()` 的返回顺序固定为 `(mass, volume, freezing, boiling, rho, cp, k, mu, h, s)`；`EGASP.prop()` 的物性代码除 `rho`/`cp`/`h`/`k`/`mu`/`s` 外也接受别名 `entropy`；`temp_unit="K"` 时温度输入与冻/沸点输出都用开尔文。`fb_props()` 只做浓度换算与冻/沸点查询，不检查温度；SR-1 在 96–100 vol% 无相界数据，冻/沸点返回 `None`。

## 原始运行时适配层

```python
from egasp.data.egw_tp5 import TP5Runtime
from egasp.data.egw_sr1 import SR1Runtime

rt = TP5Runtime()
rt.at(50.0, 25.0)  # 六物性 dict（含 s）；浓度可为 0–100 任意值
rt.at_many(50.0, [0.0, 25.0, 50.0])  # 批量温度
rt.phase(0.0, 101.0)  # "phase_invalid"
rt.phase_limits(65.0)  # (freezing_c, boiling_c)

sr1 = SR1Runtime()
sr1.at(50.0, 25.0)  # SR-1 同样按名返回；覆盖外为 NaN
```

`TP5Runtime` / `SR1Runtime` 适配内嵌在 `_egw_tp5.py` / `_egw_sr1.py` 中的系数模型，不再读取外部数据包或环境变量；模型解码与契约校验失败时抛 `RuntimeDataError`。不提供 `quality()` / `quality_envelope()` / `property()` 等离散表接口；需要 `nu/alpha/Pr` 时用 `rho/mu/cp/k` 按定义现算，不进入主适配层契约。

异常：`InvalidInputError`（NaN/Inf、非法枚举）、`PropertyOutOfRangeError`（浓度或温度越界）、`RuntimeDataError`（内嵌模型损坏或契约不符）。`RuntimeAdapter.mass_fraction()` / `volume_fraction()` 对 NaN/Inf 抛 `InvalidInputError`，超出 0–100 vol% 或 0–1 质量分数抛 `ValueError`。
