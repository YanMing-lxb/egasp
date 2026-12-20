# 精度包线与验证边界

本页记录 `egw.tp5`（EGW-TP5 0.1.16）的精度包线、独立外部参考对照与已知薄弱角；数据拟合与报告生成在 `egasp-property-lab` 仓库完成，原始报告为 `reports/accuracy/envelope.{json,md}`。

## 总体包线（tp5 0.1.16）

| 范围 | 参考 | 物性 | MAPE % | max % | 备注 |
|---|---|---|---:|---:|---|
| 纯水 0 vol%（1–99 °C） | IF97 cp + CoolProp HEOS Water | cp | 0.34 | 1.80 | 直接参考 |
| 纯水 0 vol% | CoolProp HEOS Water | rho / mu / k | 0.14 / 2.84 / 0.41 | 0.73 / 21.66 / 1.68 | mu 在 90–99 °C 偏高（MAPE 14%）为已知薄弱角 |
| 纯乙二醇 100 vol%（-10–125 °C） | REFPROP EGLYCOL | rho / mu / cp / k | 0.17 / 6.85 / 1.65 / 1.07 | 0.77 / 33.96 / 7.76 / 4.13 | n=10 |
| 混合物 2–98 vol%、-45–125 °C | REFPROP EGLYCOL&WATER | rho | 0.30 | 0.98 | 592 个单相液态状态 |
| 混合物 | REFPROP EGLYCOL&WATER | cp | 2.96 | 17.67 | 最差带：50–90 vol% 且 <0 °C（MAPE 6.9%） |
| 混合物显热差值（相对 25 °C） | REFPROP | h / s | — | h 16.9 kJ/kg（最大相对 6.0%）；s 50.7 J/(kg·K) | 属 cp 精度包线的一部分 |

h/s 采用 A1 口径由包内 cp 积分派生：\(h(T)=h_0+\int_{25}^{T}c_p\,dT\)、\(s(T)=s_0+\int_{25}^{T}c_p/T\,dT\)，不再叠加独立 `h_bias/s_bias`。内部热力学一致性（dh/dT 与 cp、ds/dT 与 cp/T 经积分重构回代）通过 0.2% 门禁，0.1.16 实测 h/s max 0.0041%/0.0037%。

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
- SR1 数据源（egw.sr1 0.1.5）的门禁与残差见实验仓 `reports/acceptance/sr1-0.1.5/report.json`：源节点直接残差 rho 0.0058%、μ 3.96%、cp 0.0277%、k 0.759%（均低于阈值），细网格热力学一致性 0.0003%。