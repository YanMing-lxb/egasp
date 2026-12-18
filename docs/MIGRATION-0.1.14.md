# EGW-TP5 0.1.13 → 0.1.14 迁移说明（主仓）

> 本文为 0.1.13 → 0.1.14 的历史迁移说明。0.1.13 是历史基线；当前数据包为 EGW-TP5 0.1.15，`h/s` 已统一为 25 °C 环境参考态叠加离线绝对基准 `h0/s0`。

## 1. h/s 参考系

0.1.13 统一以 **0 °C** 为 h/s 零点，与 TP5 运行时表 `h(0)=0` 对齐。0.1.12 的 25 °C 参考作废。

- 50 vol%：`h(0)` 从 -82,890 J/kg 变为 0；`h(25)` 从 0 变为 +82,891 J/kg。
- 旧 h 值不能直接比较；需要 25 °C 参考时显式换算，不要静默平移。

## 2. 适配层

新增 `src/egasp/data/egw_tp5.py`：

```python
from egasp.data.egw_tp5 import TP5Runtime

rt = TP5Runtime()
rt.property("mu")  # (21,176)，按名取，禁止位置索引
rt.at(50.0, 25.0)  # 五物性 dict
rt.h_from_cp(50.0, 25.0)  # 0 °C 起 cp 积分
rt.quality(0.0, 1.0, "rho")  # extrapolated
```

## 3. 主仓行为变化

- `EGASP.prop()` / `props()` 直接读 TP5 运行时包，没有旧内核回退。
- `fb_props()` 的质量/体积用 20 °C 端点密度公式；冻/沸点直接来自 TP5 运行时包的 `model.phase_surface`，不再读旧 5 °C 表。
- `compile_mixture(volume_fraction)` 是统一固定浓度入口，接受 0–1 任意体积分数；`compile_tp5_mixture()` 是快捷入口，返回 `property_names = ("rho","mu","cp","k","h")`。
- 需要回滚旧版本时整包回滚，不在运行期切换旧属性源。

## 4. 质量↔体积差异

新表在 50/70/80/90 vol% 比旧 5 °C 表质量列高约 0.33/0.64/0.67/0.66 个百分点。旧表口径已不再参与对外换算；`fb_props()` 与 `props()` 统一走新 converter。

## 5. 数组与质量

- 包内不再有 6 个 range 通道、3 个 derived range、`thermo_path_max_cp_err_pct`；需要区间用 `quality_envelope` 现算。
- `certified/engineering/estimate` 改名为 `supported/limited/extrapolated`；阈值见 `metadata.quality_policy`。
- 纯水 0–100 °C 有效；65/70 vol% 冻点 -47.742/-47.382；85–100 vol% 沸点 135.695/143.93/158.3/197.3。
- 包内无 CSV；按需 `export_csv.py --digits 8`。

## 6. 契约

`property_dataset.manifest/3`、`runtime_table/4`。主仓数据副本为 `src/egasp/data/egw-tp5/`（0.1.14 白名单 11 文件）。

## 7. API 迁移

- `compile_mixture(volume_fraction)` 与 `EGASP` 等入口统一使用 **0–1 体积分数**（`0.5` 即 50 vol%）；旧版按 0–100 百分数调用需除以 100（如 `compile_mixture(50.0)` 改为 `compile_mixture(0.5)`）；`compile_mixture_fraction()` 在当前版本已不再提供。
- `CompiledMixture.evaluate(T)` 的温度超出 -50–125 °C 会抛 `PropertyOutOfRangeError`，NaN/Inf 抛 `InvalidInputError`；需要旧版静默钳制行为时，先自行裁剪温度并记录。
- `CompiledMixture.evaluate()` 的返回顺序始终是 `property_names`（`rho, mu, cp, k, h`），不是旧版的 `rho, cp, h, k, mu`；按名取值的调用不受影响，按位置取值的调用必须改。
- CLI `--format json` 的 `results` 恒为数组；单温度结果从对象改为单元素数组，脚本需读取 `results[0]`。NaN/Inf 统一输出 `null`。

## 8. 0.1.14 reader 修复

- `RuntimeTable.sample()`、`at_many()`、`h_from_cp()` 在精确温度/浓度节点先做节点吸附，避免 `0 * NaN`；全表有限节点扫描不再出现 NaN。
- 非有限或越界输入统一返回 NaN，不再抛 `ValueError` 或把越界值钳到端点；主仓 `RuntimeAdapter` 仍对 NaN/Inf 抛 `InvalidInputError`，两层语义有意区分。
- 0.1.14 只改 reader 与元数据版本，不改数值表；回滚时整包回退，不能只替换单个 reader 文件。
