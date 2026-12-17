# EGW-TP5 0.1.14 → 0.1.15 / SR-1 0.1.3 → 0.1.4 迁移说明（主仓 0.3.4）

> 本文保留 0.1.15 初始迁移时的历史说明。当前主仓运行期已改用内嵌连续系数模型；最终数据副本的 `h/s` 统一为 25 °C 环境参考态叠加离线绝对基准 `h0/s0`（非置零）。

## 1. derived sidecar 移除

旧包内的 `egw_tp5_derived.npz` / `egw_sr1_derived.npz` 不再生成、不再随包分发。需要 `nu/alpha/Pr` 时按定义从运行时表按物性名现算：

\[
\nu = \frac{\mu}{\rho},\qquad
\alpha = \frac{k}{\rho c_p},\qquad
Pr = \frac{\mu c_p}{k}
\]

主仓 `RuntimeAdapter` 不提供 `derived()` 方法，也不读取该 sidecar；包内旧 `derived.npz` alias 已删除。需要派生量的调用方应自行从 `TP5Runtime` / `SR1Runtime` 的 `rho/mu/cp/k` 数组计算。

## 2. 包文件从 11 个变为 10 个

每个包现在包含：

```text
README.md
manifest.json
schema.json
SHA256SUMS
equation/model.json
equation/evaluate.py
equation/metrics.json
tables/runtime/egw_tp5_runtime.npz   # 或 egw_sr1_runtime.npz
tables/runtime/egw_tp5_metadata.json # 或 egw_sr1_metadata.json
tables/runtime/runtime_reader.py
```

manifest 的 `entrypoints` 只保留 `model/evaluator/metrics/runtime_npz/metadata/runtime_reader`；`aliases` 只保留 `liquid.npz` 与 `metadata.json` 两条旧路径映射。

## 3. 数值与接口不变

- TP5 两个版本的 `values`、`s`、`dh_dT`、`ds_dT`、`phase_status`、`quality_class`、`property_valid`、`thermo_valid` 逐元素一致；SR-1 同样一致。
- 就 0.1.14→0.1.15 / 0.1.3→0.1.4 的包结构与版本迁移本身而言，运行时数组名、形状、dtype、按名读取接口、相态与质量编码未改动；当时 `h/s` 仍沿用 0 °C 零点，最终 0.3.4 发布前已统一为 25 °C 环境参考态叠加离线绝对基准 `h0/s0`，因此最终 `EGASP.prop()/props()` 的 `h/s` 数值与旧 0 °C 基准不同，需按新参考态比较或取同浓度差值。

## 4. 跨平台字节确定性

- 所有文本文件统一 UTF-8 + LF；Windows 下不再写 CRLF。
- NPZ 内部 ZIP 与外层 ZIP 都固定条目顺序、1980-01-01 00:00:00 时间戳、`create_system=0` 与固定 `external_attr`。
- 外层 ZIP 使用 `ZIP_STORED`，避免不同平台 zlib 压缩实现造成字节差异。
- 构建链默认直接使用 `build-inputs/model_frozen.json` 的四物性冻结系数与 `frozen_metrics.json`；`fit_properties.py --refit` 只用于本地重拟合，不进入发布链，从而避免 SciPy/BLAS 跨平台差异进入包字节。
- 构建链新增回归断言：文本无 `\r\n`、ZIP 条目压缩方式/时间戳/元数据固定、包内无 derived sidecar。
- 已在 Windows 与 WSL Linux 对同一包目录用相同规则重建外层 ZIP，SHA256 一致：TP5 `1B80585239A8A60C12983E0050A510A1AFB044F06C19D9F64F2B54C1236519C0`，SR-1 `E4123634DBAACB6359C668519EF4F2072718F674A7EA1DB9B250AD805F4F60D6`。
- 连续两次完整重建的 ZIP SHA256 应一致；若不一致，优先检查是否绕过 `_common.freeze_npz()` 或直接写入了带时间戳的 ZIP。

## 5. 版本与校验

| 项 | 旧 | 新 |
| --- | --- | --- |
| 主仓 | 0.3.4 | 0.3.4 |
| EGW-TP5 | 0.1.14 | 0.1.15 |
| EGW-SR1 | 0.1.3 | 0.1.4 |
| 每包文件数 | 11 | 10 |
| TP5 ZIP SHA256 | `F2ECEA94B8DE9878831A9C3ECE62E032F367CD303C92B7F224B15B28D5C78F65` | `1B80585239A8A60C12983E0050A510A1AFB044F06C19D9F64F2B54C1236519C0` |
| SR-1 ZIP SHA256 | `1A55DF566F2884DDE1A5F01F0AAA0EF2BCCBF5269DCE65B0C6CEC822CB73119F` | `E4123634DBAACB6359C668519EF4F2072718F674A7EA1DB9B250AD805F4F60D6` |

主仓数据副本位于 `src/egasp/data/egw-tp5/` 与 `src/egasp/data/egw-sr1/`。升级时必须整包替换，不要只替换 `runtime_reader.py` 或 metadata；manifest、SHA256SUMS 与 ZIP 是同一版本身份。

## 6. 回滚边界

若需回退到 0.1.14 / 0.1.3，必须同时回退主仓数据副本、`TP5Runtime` / `SR1Runtime` 标签、数据完整性测试与文档版本口径。数值表虽未变，但旧包含 derived sidecar 且 manifest entrypoints 不同，不能与新包混用。
