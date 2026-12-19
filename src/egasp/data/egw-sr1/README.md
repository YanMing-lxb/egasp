# EGW-SR1 乙二醇–水六物性系数模型

> 数据集 ID：`egw.sr1` ｜ 短名：`EGW-SR1` ｜ 版本：`0.1.5`

原始表温度 -35…125 °C（5 °C 步长）、体积分数 10–90%（10% 步长）；本包在源表节点上直接拟合低阶 Chebyshev 张量系数（不经 1 °C/5 vol% 重采样），不随包附带任何查找表或 npz 数组。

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
- `h = h0 + ∫cp dT`、`s = s0 + ∫cp/T dT`，其中 `cp` 取本包拟合的 `cp` 系数（全温域解析积分），`h0/s0` 为同浓度 T0=25 °C 环境基准；不再叠加离线逐点校正项。
- `s` 已含理想混合熵，不含相变潜热与压力修正。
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

## 拟合残差（in-sample）

| 物性 | 阶数 (w×T) | 点数 | 残差 |
| --- | --- | ---: | --- |
| `rho` | 4×6 | 274 | MAPE 0.001626%，max 0.005824% |
| `mu` | 4×10 | 274 | MAPE 1.083625%，max 3.956668% |
| `cp` | 4×6 | 274 | MAPE 0.008368%，max 0.027682% |
| `k` | 4×10 | 273 | MAPE 0.092464%，max 0.759124% |
| `h` | 14×10 | 3696 | rms 0.004116，max |Δ| 0.008772 |
| `s` | 14×10 | 3696 | rms 0.00619，max |Δ| 0.015238 |

残差为 in-sample 拟合偏差：`rho/mu/cp/k` 对源表 5 °C × 10 vol% 节点，`h/s` 对由拟合 cp 解析积分得到的 21×176 内部网格；`metrics.json` 另存留一浓度列/留一温度行交叉验证指标。`mu` 在低温高黏度端相对偏差最大。

## 文件

| 路径 | 说明 |
| --- | --- |
| `equation/evaluate.py` | 标准库系数求值器，含覆盖与相态检查 |
| `equation/model.json` | 六物性 Chebyshev 系数、覆盖边界与 `phase_surface` |
| `equation/metrics.json` | 拟合残差指标（模型卡） |
| `manifest.json` | 数据集身份、入口、`model_contract` 与文件哈希 |
| `schema.json` | manifest 的 JSON Schema（draft 2020-12） |
