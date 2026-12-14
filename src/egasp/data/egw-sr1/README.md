# EGW-SR1 乙二醇–水 SR-1 五物性表

> 数据集 ID：`egw.sr1` ｜ 短名：`EGW-SR1` ｜ 版本：`0.1.4`
> 分发口径：`private_use_only`（仅内部私有，禁止再分发）。

## 数据源

Dow Chemical USA. 2001b. *Engineering manual for DOWTHERM SR-1 and DOWTHERM 4000 inhibited ethylene glycol heat transfer fluids*. Midland, MI.

原始表：温度 -35…125 °C（5 °C 步长），体积分数 10–90%（10% 步长）。未覆盖的浓度/温度格为 NaN，不做外推；`0/5/95/100 vol%` 的物性行没有数据，但 0 vol% 的冰/沸点锚点来自 SR-1 表。

原始表的 `h` 列不采用：该列参考温度不统一（-35 °C 行 50–80 vol% 全为 0，-5 °C 行 20 vol% 为 0 而 30 vol% 为 17835 J/kg），存在明显转录错误。本包 `h` 一律由 `cp` 从 0 °C 梯形积分，`s` 由 `cp/T_K` 从 0 °C 积分。

## 网格与索引

- 浓度：21 个节点，0–100 vol%（20 °C 体积分数，表索引）。
- 温度：176 个节点，-50…125 °C，步长 1 °C。
- 1 °C 网格由原始 5 °C 表线性重采样；质量分数由端点密度换算，不用旧 `eg_fb` 的质量列。
- 方程入口使用质量分数：`w = mass_pct / 100`。
- 各浓度列的可用温度区间不同：10 vol% 的 rho 从 0 °C 起，50 vol% 从 -35 °C 起，90 vol% 从 -25 °C 起；上界取冰/沸点与 125 °C 的较小值。逐格以 `property_valid` / `thermo_valid` 与 `quality_class` 为准。

## 运行时表

```python
import numpy as np

data = np.load("tables/runtime/egw_sr1_runtime.npz")
names = [str(x) for x in data["property_names"]]
i = int(np.argmin(np.abs(data["vol_pct"] - 50.0)))
j = int(np.argmin(np.abs(data["T_C"] - 25.0)))
rho = data["values"][i, names.index("rho"), j]
h = data["values"][i, names.index("h"), j]  # h(0 °C) = 0
```

也可用随包的 `runtime_reader.RuntimeTable` 按名取数。

## 数组契约

| 数组 | 形状 | dtype | 单位 | NaN 语义 |
| --- | --- | --- | --- | --- |
| `vol_pct` | (21) | float64 | vol% at 20 C | none |
| `mass_pct` | (21) | float64 | mass% | none |
| `T_C` | (176) | float64 | degC | none |
| `T_K` | (176) | float64 | K | none |
| `property_names` | (5) | U3 | - | none |
| `values` | (21, 5, 176) | float64 | by property_names | phase_invalid or table gap |
| `dh_dT` | (21, 175) | float64 | J/(kg*K) | interval boundary or table gap |
| `ds_dT` | (21, 175) | float64 | J/(kg*K^2) | interval boundary or table gap |
| `s` | (21, 176) | float64 | J/(kg*K) | phase_invalid or table gap |
| `phase_status` | (21, 176) | int8 | - | none |
| `property_valid` | (21, 176, 4) | bool | - | none |
| `quality_class` | (21, 176, 4) | int8 | - | none |
| `thermo_valid` | (21, 176, 2) | bool | - | none |
| `thermo_quality_class` | (21, 176, 2) | int8 | - | none |

`property_names` = `['rho', 'mu', 'cp', 'k', 'h']`；按名取，禁止位置猜测。
`property_valid` / `quality_class` 的最后一维只覆盖 `rho/mu/cp/k` 四个物性；`h/s` 的掩码在 `thermo_valid` / `thermo_quality_class`（最后一维 0=`h`、1=`s`）。
`h_reference_c` = 0.0 °C，`s_reference_c` = 0.0 °C；h 由 cp 从 0 °C 积分，s 由 cp/T_K 从 0 °C 积分。

## 相态与质量

- `phase_status`：{'0': 'single_phase', '1': 'phase_invalid'}；冰/沸点来自 SR-1 `eg_fb` 表的体积浓度锚点，65/70/75 vol% 的空缺点由相邻 60/80 vol% 线性补齐（约 -47 °C，低于乙二醇共晶点约 -51 °C；因表最低 -35 °C，不影响实际掩码）。
- 质量分级：{'supported': 0, 'limited': 1, 'extrapolated': 2, 'no_data': 3, 'not_applicable': 4}。
- SR-1 是冻结表，没有拟合误差模型；原始 5 °C / 10 vol% 节点标 `supported`，1 °C 或 5 vol% 插值格标 `limited`，表外/相态无效格标 `no_data`。

## 接口边界

- `equation/evaluate.py`：`evaluate(prop, w, T_C)` 以质量分数 `w` 为入口，体积分数由端点密度换算。温度或浓度超出表覆盖返回 NaN，不钳制、不外推。
- 体积分数落在 1 °C / 5 vol% 节点 `1e-3 vol%` 以内时吸附到节点，避免 10/90 vol% 端点因质量↔体积浮点往返（1 ulp 或 6 位小数舍入）落入相邻空列。
- `runtime_reader.RuntimeTable.sample()` / `h_from_cp()` 使用同一 `1e-3 vol%` 节点吸附；超出温度或浓度范围返回 NaN，不钳制。
- 精确节点之间若一端相态无效，插值结果保守返回 NaN，不做单边重归一化；需要端点的有效值时请直接查询该节点。
- 相态无效格在 `values` / `s` 中为 NaN；`evaluate` 返回 NaN，`evaluate_checked` 抛 `ValueError`。

## 与 EGW-TP5 的关系

两者使用相同的运行时数组名、顺序、dtype、相态/质量编码和按名读取接口；SR-1 只是数据源、覆盖范围和精度口径不同。默认数据源仍是 EGW-TP5。
