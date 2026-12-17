# EGW-SR1 乙二醇–水六物性系数模型

> 数据集 ID：`egw.sr1` ｜ 短名：`EGW-SR1` ｜ 版本：`0.1.4`

## 数据源

Dow Chemical USA. 2001b. *Engineering manual for DOWTHERM SR-1 and DOWTHERM 4000 inhibited ethylene glycol heat transfer fluids*. Midland, MI.

原始表温度 -35…125 °C（5 °C 步长）、体积分数 10–90%（10% 步长）；本包将该冻结表重采样后的六物性拟合成 Chebyshev 张量系数，不随包附带任何查找表或 npz 数组。

## 模型形式

- 自变量：质量分数 `w`（0–1，乙二醇）与摄氏温度 `T_C`；`x = 2w - 1`，`y = 2(T_C + 50)/175 - 1`。
- 基函数：`T_i(x) * T_j(y)` 张量积 Chebyshev 多项式；系数按 `model.json` 内数组顺序展开（先 `i` 后 `j`）。
- `mu` 在对数域拟合（`kind = cheb_log`）；`rho/cp/k/h/s` 直接线性拟合（`kind = cheb_linear`）。
- 浓度索引为 20 °C 体积分数 `vol_pct`，与质量分数按端点密度换算：`ρ_W = 998.4004207140`、`ρ_EG = 1113.5904476903` kg/m³。

## 覆盖与相态

- 有效浓度：10–90 vol%，对应质量分数 `w ∈ [0.110265, 0.909407]`；范围外不做外推。
- 有效温度：源表 -35…125 °C，且每个物性、每个浓度列还有各自的覆盖上下界（见 `model.json` 的 `coverage.properties.<prop>.lower_c/upper_c`）。
- 相态边界：`phase_surface` 给出各体积分数的冰点/沸点；超出单相液态返回 NaN / 抛错。
- `evaluate` 在覆盖外或相态无效时返回 NaN；`evaluate_checked` 抛出 `ValueError`。

## 焓 / 熵口径

- `h` / `s` 为相对环境基准 T0=25 °C、P0=101.325 kPa 的总焓/总熵（J/kg、J/(kg·K)）。
- 总焓/熵含离线绝对基准、cp 沿程积分显热与逐点校正项；`s` 已含理想混合熵，不含相变潜热与压力修正。
- 㶲：`ex = (h - h0) - T0*(s - s0)`，其中 `h0/s0` 取同浓度 T0=25 °C 处的 `h/s`。

## 用法

```python
import importlib.util, json

spec = importlib.util.spec_from_file_location("ev", "equation/evaluate.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)
model = json.loads(open("equation/model.json", encoding="utf-8").read())
print(ev.evaluate_checked("rho", 0.5, 25.0, model))
print(ev.evaluate_checked("h", 0.5, 80.0, model))
print(ev.evaluate_all(0.5, 25.0, model))
```

`PROPERTY_NAMES` = `('rho', 'mu', 'cp', 'k', 'h', 's')`；`DERIVED_NAMES` = `('nu', 'alpha', 'pr')`。

## 拟合残差（对冻结重采样 SR-1 网格，in-sample）

| 物性 | 阶数 (w×T) | 点数 | 残差 |
| --- | --- | ---: | --- |
| `rho` | 16×32 | 2262 | MAPE 0.00037%，max 0.001172% |
| `mu` | 16×64 | 2262 | MAPE 0.096452%，max 0.860902% |
| `cp` | 16×32 | 2262 | MAPE 0.001276%，max 0.011298% |
| `k` | 16×48 | 2252 | MAPE 0.007693%，max 0.176857% |
| `h` | 16×48 | 2249 | rms 0.059456，max |Δ| 0.264954 |
| `s` | 16×48 | 2249 | rms 0.00019，max |Δ| 0.000812 |

残差为对源表重采样网格的 in-sample 拟合偏差，不是独立验证；`mu` 在低温高黏度端相对偏差最大。

## 文件

| 路径 | 说明 |
| --- | --- |
| `equation/evaluate.py` | 标准库系数求值器，含覆盖与相态检查 |
| `equation/model.json` | 六物性 Chebyshev 系数、覆盖边界与 `phase_surface` |
| `equation/metrics.json` | 拟合残差指标（模型卡） |
| `manifest.json` | 数据集身份、入口、`model_contract` 与文件哈希 |
| `schema.json` | manifest 的 JSON Schema（draft 2020-12） |

## 与 EGW-TP5 的关系

两者采用相同的系数层结构、求值接口与 h/s 环境基准口径；SR-1 的系数来自冻结表拟合，覆盖范围与残差口径不同。默认数据源仍是 EGW-TP5。
