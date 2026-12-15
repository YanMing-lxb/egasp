# EGW-TP5 乙二醇–水五物性网格数据集

> 数据集 ID：`egw.tp5` ｜ 短名：`EGW-TP5` ｜ 版本：`0.1.15`
> 分发口径：`private_use_only`（仅内部私有，禁止再分发）。

## 网格与索引

- 浓度：21 个节点，0–100 vol%（20 °C 体积分数，表索引）。
- 温度：176 个节点，-50…125 °C，步长 1 °C。
- 方程入口使用质量分数：`w = mass_pct / 100`；不要拿 50.0 直接当质量分数。

## 浓度基准

- `vol_pct` = 20 °C 表观体积分数（0–100）。
- `mass_pct` 由端点密度换算：`m = φρ_EG / (φρ_EG + (1-φ)ρ_W)`，`ρ_W = 998.400421`、`ρ_EG = 1113.590448` kg/m³。
- 方程入口参数 `w` 是 0–1 质量分数；表索引是 0–100 vol%。

## 运行时表（固定浓度批量计算）

```python
import numpy as np

data = np.load("tables/runtime/egw_tp5_runtime.npz")
names = [str(x) for x in data["property_names"]]
i = int(np.argmin(np.abs(data["vol_pct"] - 50.0)))
j = int(np.argmin(np.abs(data["T_C"] - 25.0)))
rho = data["values"][i, names.index("rho"), j]
mu = data["values"][i, names.index("mu"), j]
h = data["values"][i, names.index("h"), j]  # 总焓：T0 基准 + 显热 + 离线校正
```

或使用随包的按名读取器：

```python
from runtime_reader import RuntimeTable

rt = RuntimeTable("tables/runtime/egw_tp5_runtime.npz")
point = rt.at(i, j)  # {'rho':..., 'mu':..., 'cp':..., 'k':..., 'h':...}
many = rt.at_many(i, [0.0, 25.0, 80.0])
```

## 方程入口（非节点浓度、需要相态检查）

```python
import importlib.util, json

spec = importlib.util.spec_from_file_location("ev", "equation/evaluate.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)
model = json.loads(open("equation/model.json", encoding="utf-8").read())
w = float(data["mass_pct"][i]) / 100.0
print(ev.evaluate_checked("mu", w, 25.0, model))
```

## 数组契约

| 数组 | 形状 | dtype | 单位 | NaN 语义 |
| --- | --- | --- | --- | --- |
| `vol_pct` | (21) | float64 | vol% at 20 C | none |
| `mass_pct` | (21) | float64 | mass% | none |
| `T_C` | (176) | float64 | degC | none |
| `T_K` | (176) | float64 | K | none |
| `property_names` | (5) | U3 | - | none |
| `values` | (21, 5, 176) | float64 | by property_names | phase_invalid |
| `dh_dT` | (21, 175) | float64 | J/(kg*K) | interval boundary or phase_invalid |
| `ds_dT` | (21, 175) | float64 | J/(kg*K^2) | interval boundary or phase_invalid |
| `s` | (21, 176) | float64 | J/(kg*K) | phase_invalid |
| `phase_status` | (21, 176) | int8 | - | none |
| `property_valid` | (21, 176, 4) | bool | - | none |
| `quality_class` | (21, 176, 4) | int8 | - | none |
| `thermo_valid` | (21, 176, 2) | bool | - | none |
| `thermo_quality_class` | (21, 176, 2) | int8 | - | none |
| `baseline_h0` | (21) | float64 | J/kg (REFPROP mixture absolute enthalpy at T0) | none |
| `baseline_s0` | (21) | float64 | J/(kg*K) (REFPROP mixture absolute entropy at T0) | none |
| `excess_hE` | (21, 176) | float64 | J/kg (reference excess enthalpy, NOT added to total table) | phase_invalid or excess decomposition unavailable |
| `excess_sE` | (21, 176) | float64 | J/(kg*K) (reference excess entropy, NOT added to total table) | phase_invalid or excess decomposition unavailable |
| `excess_valid` | (21, 176) | bool | - | none |

`property_names` = `['rho', 'mu', 'cp', 'k', 'h']`；按名取，禁止位置猜测。
`h_reference_c` = 25.0 °C，`s_reference_c` = 25.0 °C；环境基准 T0，总表含离线 REFPROP 绝对基准 h0/s0 + 显热 + 校正。
h/s 的掩码在 `thermo_valid`，不在 `property_valid`（后者只覆盖 rho/mu/cp/k）。
- 压力口径：常压 101.325 kPa；高温近沸腾段不含压力对 cp/h/s 的修正。
- 焓/熵构造：H = h0 + sensible enthalpy integral (cp trapezoid, reference T0) + h_bias; S = s0 + sensible entropy integral (cp/T_K trapezoid, reference T0) + s_bias. h0/s0 are offline REFPROP mixture absolute baseline at T0; mixing entropy is already contained in s0. h_bias/s_bias are offline pointwise 5 vol% x 1 C additive corrections against REFPROP increments (no bin averaging).
- 超额项：excess_hE/excess_sE are offline REFPROP decomposition reference terms only; they are NOT added to the total H/S table. Valid cells are flagged in excess_valid.
- 适用边界：Single-phase liquid at atmospheric pressure only. Excludes latent heat and pressure correction. Two-phase, high-pressure, composition change and out-of-domain cases must fall back to REFPROP or recalibration; the proxy table must not be extrapolated outside the calibrated domain.
- 差分格式：dh_dT[j] = mean(cp[j], cp[j+1]); ds_dT[j] = mean(cp[j]/T_K[j], cp[j+1]/T_K[j+1]); interval finite-difference over adjacent 1 C nodes; NaN on phase-invalid or table-gap intervals.
- 依赖关系：h/s are derived solely from cp along the temperature path; their uncertainty inherits the cp model and is independent of mu accuracy.

## 相态与质量

- `phase_status`：{'0': 'single_phase', '1': 'phase_invalid'}；相态只由物理冻/沸点决定。
- 质量分级：{'supported': 0, 'limited': 1, 'extrapolated': 2, 'no_data': 3, 'not_applicable': 4}。
- `rho`：supported ≤ 2%，limited ≤ 4%；误差为 in-sample 局部邻域最大相对误差，不是独立验证。
- `mu`：supported ≤ 15%，limited ≤ 30%；误差为 in-sample 局部邻域最大相对误差，不是独立验证。
- `cp`：supported ≤ 5%，limited ≤ 10%；误差为 in-sample 局部邻域最大相对误差，不是独立验证。
- `k`：supported ≤ 5%，limited ≤ 10%；误差为 in-sample 局部邻域最大相对误差，不是独立验证。
- `mu` 验证：35 个点、2 个实验室，MAPE 4.06%、max 9.4%；状态 `not_passed_labs_lt_3`。mu 是按工程估算使用，不应视为已独立验证通过。
- 覆盖规则：{'interpolated': 'no cap', 'one_sided': 'limited', 'extrapolated': 'extrapolated', 'none': 'extrapolated', 'sparse_nearest_3': 'limited'}；not independent validation; mu max observed error 24.6%

## 文件
| 路径 | 说明 |
| --- | --- |
| `equation/evaluate.py` | 标准库求值入口，含域/相态检查 |
| `equation/model.json` | rho/mu/cp/k 系数与 `phase_surface` |
| `equation/metrics.json` | 四物性训练/留出指标（模型卡） |
| `tables/runtime/egw_tp5_runtime.npz` | 五物性固定浓度运行时表 |
| `tables/runtime/egw_tp5_metadata.json` | 网格、数组契约、单位、相态/质量图例 |
| `tables/runtime/runtime_reader.py` | 按名取物性与批量插值 |
| `manifest.json` | 数据集身份、入口、`runtime_contract` 与文件哈希 |
| `schema.json` | manifest 的 JSON Schema（draft 2020-12） |

## CSV（按需导出，不随包）

```bash
python scripts/release/export_csv.py --digits 8 [--gzip]
```

CSV 只用于人读/抽查；热路径请用 npz 固定浓度切片。

## 兼容旧路径

旧表名只作为 manifest alias，不复制实体文件：

| 旧路径 | 新路径 |
| --- | --- |
| `tables/runtime/liquid.npz` | `tables/runtime/egw_tp5_runtime.npz` |
| `tables/runtime/metadata.json` | `tables/runtime/egw_tp5_metadata.json` |
