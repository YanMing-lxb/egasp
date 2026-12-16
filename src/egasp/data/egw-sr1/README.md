# EGW-SR1 乙二醇–水 SR-1 五物性表

> 数据集 ID：`egw.sr1` ｜ 短名：`EGW-SR1` ｜ 版本：`0.1.4`
> 分发口径：`private_use_only`（仅内部私有，禁止再分发）。

## 数据源

Dow Chemical USA. 2001b. *Engineering manual for DOWTHERM SR-1 and DOWTHERM 4000 inhibited ethylene glycol heat transfer fluids*. Midland, MI.

原始表：温度 -35…125 °C（5 °C 步长），体积分数 10–90%（10% 步长）。未覆盖的浓度/温度格为 NaN，不做外推；`0/5/95/100 vol%` 的物性行没有数据，但 0 vol% 的冰/沸点锚点来自 SR-1 表。

原始表的 `h` 列不采用：该列参考温度不统一（-35 °C 行 50–80 vol% 全为 0，-5 °C 行 20 vol% 为 0 而 30 vol% 为 17835 J/kg），存在明显转录错误。本包 `h/s` 以环境基准 T0=25 °C 的离线 REFPROP 绝对基准 h0/s0 为起点，叠加 cp 梯形显热积分与离线逐点校正量；理想混合熵已含在 s0 内。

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
h = data["values"][i, names.index("h"), j]  # 总焓，含 T0 基准 + 显热 + 离线校正
```

也可用随包的 `runtime_reader.RuntimeTable` 按名取数：

```python
import importlib.util

spec = importlib.util.spec_from_file_location("reader", "tables/runtime/runtime_reader.py")
rr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rr)
rt = rr.RuntimeTable("tables/runtime/egw_sr1_runtime.npz")
point = rt.at(10, 75)  # 50 vol%, 25 °C
```

## 数组契约

| 数组 | 形状 | dtype | 单位 | NaN 语义 |
| --- | --- | --- | --- | --- |
| `vol_pct` | (21) | float64 | vol% at 20 C | none |
| `mass_pct` | (21) | float64 | mass% | none |
| `T_C` | (176) | float64 | degC | none |
| `T_K` | (176) | float64 | K | none |
| `property_names` | (5) | U3 | - | none |
| `values` | (21, 5, 176) | float64 | by property_names | phase_invalid, table gap, or calibration_unavailable |
| `dh_dT` | (21, 175) | float64 | J/(kg*K) | interval boundary or table gap |
| `ds_dT` | (21, 175) | float64 | J/(kg*K^2) | interval boundary or table gap |
| `s` | (21, 176) | float64 | J/(kg*K) | phase_invalid, table gap, or calibration_unavailable |
| `phase_status` | (21, 176) | int8 | - | none |
| `property_valid` | (21, 176, 4) | bool | - | none |
| `quality_class` | (21, 176, 4) | int8 | - | none |
| `thermo_valid` | (21, 176, 2) | bool | - | none |
| `thermo_quality_class` | (21, 176, 2) | int8 | - | none |
| `baseline_h0` | (21) | float64 | J/kg (REFPROP 绝对焓基准, T0) | none |
| `baseline_s0` | (21) | float64 | J/(kg*K) (REFPROP 绝对熵基准, T0) | none |
| `excess_hE` | (21, 176) | float64 | J/kg (参考超额焓, 不并入总表) | phase_invalid or unavailable |
| `excess_sE` | (21, 176) | float64 | J/(kg*K) (参考超额熵, 不并入总表) | phase_invalid or unavailable |
| `excess_valid` | (21, 176) | bool | - | none |

`property_names` = `['rho', 'mu', 'cp', 'k', 'h']`；按名取，禁止位置猜测。`s` 存为独立数组，经 `evaluate('s', ...)` 暴露，与 h 同一套相态/NaN 规则。
`property_valid` / `quality_class` 的最后一维只覆盖 `rho/mu/cp/k` 四个物性；`h/s` 的掩码在 `thermo_valid` / `thermo_quality_class`（最后一维 0=`h`、1=`s`）。
`h_reference_c` = `s_reference_c` = 25.0 °C（环境基准 T0）；总表 `H = h0 + 显热焓积分(cp 梯形, 参考 T0) + h_bias`，`S = s0 + 显热熵积分(cp/T_K 梯形, 参考 T0) + s_bias`。h0/s0 为离线 REFPROP 混合物在 T0 的绝对基准，混合熵已含在 s0；h_bias/s_bias 为离线全网格 5 vol%×1 °C 逐点加性校正（不做箱均值平滑）。

- 压力口径：常压 101.325 kPa；高温近沸腾段不含压力对 cp/h/s 的修正。
- 熵口径：以 T0=25 °C 单相液态 REFPROP 绝对熵为基准，已含理想混合熵；不含超额熵分项叠加、相变潜热与压力修正。超额焓/熵仅作离线分解参考项留存（`excess_hE/excess_sE`，不并入总表 H/S）；㶲平衡用 `ex = (h-h0) - T0*(s-s0)`，熵平衡用表内绝对熵差。
- 差分格式：`dh_dT[j] = mean(cp[j], cp[j+1])`；`ds_dT[j] = mean(cp[j]/T_K[j], cp[j+1]/T_K[j+1])`，相邻 1 °C 节点均值区间差分，相态无效/缺口区间为 NaN。
- 依赖关系：h/s 仅由 cp 沿温度路径积分得到，不确定度继承重采样 cp 表，与 mu 精度无关。
- 重采样：rho/mu/cp/k 由 5 °C / 10 vol% 源表线性重采样到共享 1 °C / 5 vol% 网格；仅在相邻有限源节点之间插值，覆盖表外与源表内部 NaN 缺口均保持 NaN、不外推；线性插值可能平滑拐点附近的 cp 峰形，未单独附重采样不确定度模型。
- 网格缺口：共享网格跨度 -50…125 °C，-35 °C 以下格全部为 NaN（源表下限 -35 °C）。

## 相态与质量

- `phase_status`：{'0': 'single_phase', '1': 'phase_invalid'}；冰/沸点来自 SR-1 `eg_fb` 表的体积浓度锚点，65/70/75 vol% 的空缺点由相邻 60/80 vol% 线性补齐（约 -47 °C，低于乙二醇共晶点约 -51 °C；因表最低 -35 °C，不影响实际掩码）。
- 质量分级：{'supported': 0, 'limited': 1, 'extrapolated': 2, 'no_data': 3, 'not_applicable': 4}。
- SR-1 是冻结表，没有拟合误差模型；原始 5 °C / 10 vol% 节点标 `supported`，1 °C 或 5 vol% 插值格标 `limited`，表外/相态无效/校正不可用格标 `no_data`。

## 接口边界

- `equation/evaluate.py`：`evaluate(prop, w, T_C)` 以质量分数 `w` 为入口，体积分数由端点密度换算；`prop` 可取 `rho/mu/cp/k/h/s`。温度或浓度超出表覆盖返回 NaN，不钳制、不外推。
- 体积分数落在 1 °C / 5 vol% 节点 `1e-3 vol%` 以内时吸附到节点，避免 10/90 vol% 端点因质量↔体积浮点往返（1 ulp 或 6 位小数舍入）落入相邻空列。
- `runtime_reader.RuntimeTable.sample()` 使用同一 `1e-3 vol%` 节点吸附；超出温度或浓度范围返回 NaN，不钳制。
- 精确节点之间若一端相态无效，插值结果保守返回 NaN，不做单边重归一化；需要端点的有效值时请直接查询该节点。
- 相态无效或离线校正不可用的格在 `values`(h) / `s` 中为 NaN；`evaluate` 返回 NaN，`evaluate_checked` 抛 `ValueError`。

## 与 EGW-TP5 的关系

两者使用相同的运行时数组名、顺序、dtype、相态/质量编码和按名读取接口；SR-1 只是数据源、覆盖范围和精度口径不同。默认数据源仍是 EGW-TP5。
