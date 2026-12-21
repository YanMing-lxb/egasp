# STAR-CCM+ Table(T) 物性表导出

`egasp starccm`（别名 `egasp ccm`）子命令按体积分数导出一张可直接导入 Simcenter STAR-CCM+ 的
`Table(T)` 物性表 CSV，用于单相乙二醇水溶液液冷/换热仿真的温度相关物性。

## 命令用法

```powershell
egasp starccm 0.5                    # 体积分数 50%，写入当前目录 egw50.csv
egasp starccm 0.4 -o egw40.csv       # 指定输出文件路径并写入 egw40.csv
egasp ccm                            # 别名，省略体积分数默认 0.5，写入 egw50.csv
egasp starccm 0.5 -vb                # 同时输出 DEBUG 日志到标准错误
egasp starccm --help                 # 查看网格与 STAR-CCM+ 设置提示
```

- 子命令名 `starccm` 与 `ccm` 互为别名；浓度参数可省略，默认 `0.5`（50 vol%）。
- 浓度参数是 **20 °C 名义体积分数**（0–1 小数，`0.5` 即 50 vol%），固定使用 TP5 数据集。
- 省略 `-o/--output` 时默认文件名为 `egw<体积百分比>.csv`（如 `0.5` → `egw50.csv`，
  `0.125` → `egw12.5.csv`）。
- 成功时退出码 0，标准输出以 74 列版式打印导出摘要，并默认附上「STAR-CCM+ 设置」教程；
  命令行用法错误退出码 2；分数非法或文件不可写退出码 1；内部错误退出码 3。
- 只输出 STAR-CCM+ 单相液冷所需的四列物性，不含 `h`、`s`。

## CSV 格式

UTF-8 编码、LF 换行、ASCII 表头，首行为：

```
T_K,rho,cp,k,mu
```

| 列 | 含义 | 单位 |
|---|---|---|
| `T_K` | 温度 | K |
| `rho` | 密度 | kg/m³ |
| `cp` | 比热容 | J/(kg·K) |
| `k` | 导热系数 | W/(m·K) |
| `mu` | 动力黏度 | Pa·s |

数值以双精度最短往返十进制格式写出，不做截断舍入；温度列的上下端点精确等于该浓度的
`valid_range`（`模型域 ∩ 相界 ∩ 六物性覆盖`）在开尔文下的边界。

## 温度网格设计

采用**覆盖 `valid_range` 的均匀笛卡尔网格**：

- 区间数 `ceil((T_max - T_min) / 0.25 K)`，实际步长不超过 0.25 K，首末点精确落在有效域两端；
- 行数约 400–670 行（例如 50 vol% 为 582 行，`-37.491–107.636 °C`），单个 CSV 约 20–60 KB；
- 均匀等距使 STAR-CCM+ 将表识别为 1D Cartesian 表，**可开启 Cubic Interpolation**，
  且查表走等距索引（无需二分查找），内存占用仅几十 KB，求解器内开销可忽略；
- 表外温度由 STAR-CCM+ 钳位到最近端点值；egasp 自身在 `valid_range` 外会抛
  `PropertyOutOfRangeError`，因此导出脚本只生成有效域内的点。

精度验证（用局部三次 Hermite / Catmull-Rom 代理求解器 Cubic Interpolation，对
0–100 vol% 以 2 vol% 步长扫描全部浓度，相对 egasp 直接求值的最大偏差）：

| 物性 | 全浓度最坏偏差 | 30–50 vol% 常规区间 |
|---|---:|---:|
| `rho` / `cp` / `k` | ≤ 0.0002% | ≤ 0.0002% |
| `mu` | ≤ 0.22%（约 72 vol% 冰点附近，μ 达数千 mPa·s） | ≤ 0.005% |

若需比 0.25 K 更密或更疏的网格，可在 Python 中调用内部函数
`egasp._starccm.write_starccm_table(volume_fraction, output, max_step_k=...)`。

## STAR-CCM+ 中的设置步骤

1. `Tools > Tables` 右键 → `New Table > File Table`，选择导出的 CSV（表名建议用
   `EGW50` 这类无空格、无特殊字符的 ASCII 名称）。
2. `Physics > Material Properties` 中把以下四项的 `Method` 都设为 **Table(T)**：
   - `Density`：`Table: Data` 选 `rho`
   - `Specific Heat`：`Table: Data` 选 `cp`
   - `Thermal Conductivity`：`Table: Data` 选 `k`
   - `Dynamic Viscosity`：`Table: Data` 选 `mu`
   - 四项的 `Table: Temperature` 都选 `T_K`，`Input Table` 都选同一张表。
3. 勾选 **Cubic Interpolation**（仅对 1D Cartesian/结构化表可用，本表为等距笛卡尔表）。
4. 运行后检查全场温度是否落在表温区内；超出时 STAR-CCM+ 静默钳位到端点值，不会报错。

导入后的模板 CSV 可用 `test -f` 或任意文本编辑器核对表头与行数；浓度扫描时可录制一段
Java 宏重复上述导入与绑定步骤，每个算例前调用一次 `egasp starccm <VOLUME_FRACTION>` 重新生成表，
导出耗时约 10 ms 量级。

## 适用边界

- 仅单相液态、仅依赖浓度与温度，参考压力 101.325 kPa，不含压力维度、相变、表面张力。
- 精度包线与已知薄弱角见[精度包线](accuracy.md)：`cp` 在 50–90 vol% 且 < 0 °C 区间、
  `mu` 在纯水近沸点与纯乙二醇高温/低温端偏差较大，定量验证前请对照该页。
- 与 `Table(P)` 或双相模型不兼容；不支持空间上浓度变化的混合过程。