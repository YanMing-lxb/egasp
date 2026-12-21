# 精度包线与验证边界

本页记录 `egw.tp5`（EGW-TP5 0.1.17）的精度包线、独立外部参考对照与已知薄弱角；数据拟合与报告生成在 `egasp-property-lab` 仓库完成，原始报告为 `reports/accuracy/envelope.{json,md}`。

## 总体包线（tp5 0.1.17）

| 范围 | 参考 | 物性 | MAPE % | max % | 备注 |
|---|---|---|---:|---:|---|
| 纯水 0 vol%（1–99 °C） | IF97 cp + CoolProp HEOS Water | cp | 0.34 | 1.80 | 直接参考 |
| 纯水 0 vol% | CoolProp HEOS Water | rho / mu / k | 0.14 / 2.84 / 0.41 | 0.73 / 21.66 / 1.68 | mu 在 90–99 °C 偏高（MAPE 14%）为已知薄弱角 |
| 纯乙二醇 100 vol%（-10–125 °C） | REFPROP EGLYCOL | rho / mu / cp / k | 0.17 / 6.85 / 1.65 / 1.07 | 0.77 / 33.96 / 7.76 / 4.13 | n=10 |
| 混合物 2–98 vol%、-45–125 °C | REFPROP EGLYCOL&WATER | rho | 0.30 | 0.98 | 592 个单相液态状态 |
| 混合物 | REFPROP EGLYCOL&WATER | cp | 2.96 | 17.67 | 最差带：50–90 vol% 且 <0 °C（MAPE 6.9%） |
| 混合物显热差值（相对 25 °C） | REFPROP | h / s | — | h 16.9 kJ/kg（最大相对 6.0%）；s 50.7 J/(kg·K) | 属 cp 精度包线的一部分 |

h/s 采用 A1 口径由包内 cp 积分派生：\(h(T)=h_0+\int_{25}^{T}c_p\,dT\)、\(s(T)=s_0+\int_{25}^{T}c_p/T\,dT\)，不再叠加独立 `h_bias/s_bias`。内部热力学一致性（dh/dT 与 cp、ds/dT 与 cp/T 经积分重构回代）门禁收紧为 TP5 0.01%、SR1 0.005%。

## 留出源与独立验证

- cp、k 的拟合留出源指标（按来源划分，非独立实验室验证）：cp 5×4 阶、lam=1e-3，holdout MAPE 3.53% / max 8.03%；k 2×2 阶、lam=1e-3，holdout MAPE 2.65% / max 6.46%。k 留出 max ≤5% 的初始目标因留出源之间本身存在分歧未达成，已在 `property_order_scan.json` 与 metrics 如实记录，未通过调权重凑指标。
- 纯水 k 在 100 °C 附近由旧版偏低约 6.6% 修正为 0.67991 W/(m·K)（接近 NIST 0.679）。
- μ 独立验证实验室数当前为 2（corradini1995x1993、dizechi1982），未达 3 实验室门槛，门禁如实记为未过。
- REFPROP 对含水摩尔分数 >5% 的乙二醇水溶液不提供混合输运模型（TRNPRP error 541），因此混合物 μ/k 不做 REFPROP 逐点对照，仅由留出源观测、独立验证文件与 SR1 验收报告评估。

## 已知薄弱角

- 纯水近沸点（90–99 °C）μ 偏高：MAPE 14.0%、max 21.7%（相对 CoolProp HEOS），未纳入本轮拟合改动。
- 50–90 vol% 低温区 cp 偏差最大（MAPE 6.9%、max 17.7%），对应 holdout cp 在 10–50 vol% 0–50 °C 带 MAPE 6.3%。
- h/s 与 REFPROP 绝对值的偏差反映 cp 口径差异，不强行贴合外部绝对基准。

## 门禁与复现

- 实验仓（`egasp-property-lab` 目录内执行）：`just validate` 重新生成 `reports/accuracy/envelope.json` 与 `envelope.md`；`just diagnose` 输出 h/s–cp 一致性诊断。
- `final_acceptance.py` 读取 envelope 摘要并执行阈值门禁与相对 `reports/accuracy/baseline.json` 的回退阻断（5% 相对 + 0.05 个百分点容差）；`--update-baseline` 用于在确认新包后刷新基线。
- SR1 数据源（egw.sr1 0.1.6）的门禁与残差见实验仓 `reports/acceptance/sr1-0.1.6/report.json`：源节点直接残差 rho 0.0058%、μ 3.96%、cp 0.0277%、k 0.759%（均低于阈值），细网格热力学一致性 0.0003%。

## v0.3.5 内核重构的数值验收

v0.3.5 公共契约重构只改变求值代数顺序与反解实现，不重拟合、不改内嵌数据包 `_egw_tp5.py` / `_egw_sr1.py`：

- 六物性标量/数组全网格对照旧实现：按各物性网格最大绝对值归一化的最大相对差 ≤1e-12（典型 ~1e-15）；`h` 在零交点附近受大系数多项式抵消影响存在 ~1e-11 量级绝对舍入，但其相对物性量程仍为机器精度量级，且新实现与高精度求和的偏差小于旧实现。
- `temperature(h=/s=)` 使用惰性 49 点单调三次 Hermite 锚点 + 区间定位 + safeguarded Newton，以现有 `h(T)` / `s(T)` / `cp` 曲面为唯一权威；与旧实现最大温度差 ≤1e-9 K（实测 ~1.5e-13 K），温度等效残差 ≤1e-11 K。
- 有效域判定与异常语义保持：`model_temperature_range`（模型域）、`freezing_point` / `boiling_point`（物理相界）、`valid_range`（可用单相温区）仍严格区分；域外抛 `PropertyOutOfRangeError`。

可重复验收：

```powershell
uv run --locked python tools/benchmark_api.py
uv run --locked python tools/benchmark_api.py --old-src <旧版 src 目录> --json
```

基准与回归测试：`tools/benchmark_api.py`（性能目标 + 全网格/反解精度 + 可选旧实现对照）与 `tests/regressions/test_api_precision.py`（标量/数组全网格一致、反解误差、Newton 残差、锚点热启动一致性）。