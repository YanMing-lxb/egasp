# EGW-TP5 乙二醇–水六物性系数模型

> 数据集 ID：`egw.tp5` ｜ 短名：`EGW-TP5` ｜ 版本：`0.1.15`

## 模型形式

- 自变量：质量分数 `w`（0–1，乙二醇）与摄氏温度 `T_C`；`x = 2w - 1`，`y = 2(T_C + 50)/175 - 1`。
- 基函数：`T_i(x) * T_j(y)` 张量积 Chebyshev 多项式；系数按 `model.json` 内数组顺序展开（先 `i` 后 `j`，共 `(degree_w+1)*(degree_t+1)` 项）。
- 物性范围：`rho` / `mu` / `cp` / `k` 四个拟合物性，`h` / `s` 两个总热力学量；`nu` / `alpha` / `pr` 由核心四物性派生，`dh` / `ds` 为相对 T0 的显热增量。

| 物性 | 类型 | 变换 | 阶数 (w×T) | 系数个数 |
| --- | --- | --- | --- | ---: |
| `rho` | `global` | `log` | 6×5 | 42 |
| `mu` | `log_cheb_reciprocal` | `log` | 5×7 | 48 |
| `cp` | `global_cheb` | `log` | 5×4 | 30 |
| `k` | `global_cheb` | `log` | 2×2 | 9 |
| `h` | `cheb_linear` | `identity` | 14×14 | 225 |
| `s` | `cheb_linear` | `identity` | 14×14 | 225 |

## 焓 / 熵口径

- `h` / `s` 为相对环境基准 T0=25 °C、P0=101.325 kPa 的总焓/总熵（J/kg、J/(kg·K)）。
- 总焓/熵含离线绝对基准 h0/s0、cp 沿程积分显热与逐点校正项；`s` 已含理想混合熵，不含相变潜热与压力修正。
- 㶲：`ex = (h - h0) - T0*(s - s0)`，其中 `h0/s0` 取同浓度 T0 处的 `h/s`。
- `dh` / `ds` 仅为相对 T0 的显热增量（由 cp 在 1 °C 网格上梯形积分），不含绝对基准与校正项；总焓/总熵请直接用 `h` / `s`。

## 用法

```python
import importlib.util, json

spec = importlib.util.spec_from_file_location("ev", "equation/evaluate.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)
model = json.loads(open("equation/model.json", encoding="utf-8").read())
print(ev.evaluate_checked("rho", 0.50, 25.0, model))
print(ev.evaluate_checked("h", 0.50, 80.0, model))
print(ev.evaluate_checked("s", 0.50, 80.0, model))
print(ev.evaluate_all(0.50, 25.0, model))
```

`evaluate(prop, w, T_C, model)` 为低层入口，不做域/相态检查；`evaluate_checked` 在域外或相态无效时抛出 `DomainError`；`evaluate_all` 一次返回全部 11 个物性与 `phase_status`。

## 适用域与相态

- 质量分数：[0.0, 1.0]；温度：[-50.0, 125.0] °C。
- `phase_surface` 给出各质量分数节点的冻结/沸点；默认拒绝跨相界工况，`allow_extrapolation=True` 可仅在单相域外强行求值（仍受网格边界约束）。
- `rho` / `mu` / `cp` / `k` / `h` / `s` 均为常压液态口径，压力修正、相变潜热与域外工况需另用其他数据源。

## 拟合指标（模型卡）

| 物性 | 指标 |
| --- | --- |
| `rho` | 训练 n=700，MAPE 0.21%，max 1.172%；留出 MAPE -%，max -% |
| `mu` | 训练 n=979，MAPE 4.169%，max 24.63%；留出 MAPE -%，max -% |
| `cp` | 训练 n=573，MAPE 1.6664%，max 8.1016%；留出 MAPE 3.5327%，max 8.0324% |
| `k` | 训练 n=486，MAPE 2.3468%，max 16.4153%；留出 MAPE 2.4172%，max 7.1653% |
| `h` | 曲面拟合 14×14，rms 0.00695，max |Δ| 0.028533 |
| `s` | 曲面拟合 14×14，rms 0.005711，max |Δ| 0.015766 |

拟合指标为 in-sample/留出集统计，不是独立验证；各物性精度档位与验证状态以 `equation/metrics.json` 为准。

## 文件

| 路径 | 说明 |
| --- | --- |
| `equation/evaluate.py` | 标准库系数求值器，含域/相态检查 |
| `equation/model.json` | 六物性 Chebyshev 系数与 `phase_surface` |
| `equation/metrics.json` | 拟合指标（模型卡） |
| `manifest.json` | 数据集身份、入口、`model_contract` 与文件哈希 |
| `schema.json` | manifest 的 JSON Schema（draft 2020-12） |

本包为纯方程系数层，不包含运行时表、npz 数组或 CSV 导出。
