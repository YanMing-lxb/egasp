# Excel / WPS 工作表公式参考

EGASP 在 Windows x64 Microsoft Excel 和支持 VBA 的 Windows x64 WPS 表格中提供相同的工作表函数。安装时勾选对应宿主，重启表格程序并确认已启用 `EGASP.xlam`。函数直接写在工作表单元格里。安装、注册与宏策略说明见 [表格版安装指南](spreadsheet_setup.md)。

```excel
=EG_RHO("volume",50%,25)
```

结果约为 **1071.11 kg/m³**。如果软件的区域设置用分号分隔参数，同一个公式写成 `=EG_RHO("volume";50%;25)`。

## 参数和有效范围

| 参数 | 写法 |
|---|---|
| `conc_type` | `"volume"` 或 `"v"` 表示体积浓度，`"mass"` 或 `"m"` 表示质量浓度。大小写均可，空字符串 `""` 按体积浓度处理。 |
| `conc` | 输入数值分数，例如 `0.5` 或 `50%` 表示 50%。直接输入 `50` 会超出浓度范围。 |
| `temp_c` | 摄氏温度。工作表函数统一使用 °C，对带温度参数的函数接受 −35 至 125 °C。部分浓度和属性的实际可用温度范围更窄。 |
| `property` | 仅用于 `EG_PROPERTY`。填写下表中的短名或长名，均可使用大小写。 |

密度、比热容、焓、导热系数和黏度使用体积浓度 **10% 至 90%** 的物性表。传入质量浓度时，先转换为体积浓度，再按这个范围校验。冰点、沸点和浓度换算使用单独的 **0% 至 95%** 数据表，个别区间可能缺值。

## 可用公式

| 专用公式 | `EG_PROPERTY` 的键 | 返回值及单位 |
|---|---|---|
| `EG_RHO(conc_type, conc, temp_c)` | `rho`、`density` | 密度，kg/m³ |
| `EG_CP(conc_type, conc, temp_c)` | `cp`、`specific_heat` | 比热容，J/(kg·K) |
| `EG_PROPERTY("h", conc_type, conc, temp_c)` | `h`、`enthalpy` | 相对于同浓度物性表参考点的焓，J/kg |
| `EG_K(conc_type, conc, temp_c)` | `k`、`thermal_conductivity` | 导热系数，W/(m·K) |
| `EG_MU(conc_type, conc, temp_c)` | `mu`、`viscosity` | 动力黏度，Pa·s |
| `EG_TF(conc_type, conc)` | `freezing`、`freezing_point` | 冰点，°C |
| `EG_TB(conc_type, conc)` | `boiling`、`boiling_point` | 沸点，°C |
| `EG_MASS(conc_type, conc, temp_c)` | `mass`、`mass_concentration` | 质量浓度，百分数数值 |
| `EG_VOL(conc_type, conc, temp_c)` | `volume`、`volume_concentration` | 体积浓度，百分数数值 |

`EG_PROPERTY(property, conc_type, conc, temp_c)` 始终接收四个参数。查询冰点、沸点或浓度换算时，温度会校验，但不参与这些结果的计算。此时可以填 `25`。专用冰沸点函数只有两个参数，内部使用 `25`。

## 计算示例

同一溶液使用体积浓度 50%、温度 25 °C 时，可用以下结果核对加载项。

| 示例公式 | 预期结果 |
|---|---:|
| `=EG_RHO("volume",50%,25)` | 1071.11 |
| `=EG_CP("volume",50%,25)` | 3300 |
| `=EG_PROPERTY("h","volume",50%,25)` | 191045 |
| `=EG_K("volume",50%,25)` | 0.37 |
| `=EG_MU("volume",50%,25)` | 0.00339 |
| `=EG_TF("volume",50%)` | −37 |
| `=EG_TB("volume",50%)` | 107.44 |
| `=EG_MASS("volume",50%,25)` | 52.4 |
| `=EG_VOL("mass",30%,25)` | 27.7 |

### 引用单元格和按温度批算

在 `B1` 填浓度类型 `mass`，在 `B2` 填质量浓度 `30%`，在 A 列从第 5 行开始填各行的摄氏温度。在 `B5` 写下面的公式，再向下填充。温度为 25 °C 的行应得到约 `1039.7803`。

```excel
=EG_RHO($B$1,$B$2,A5)
```

属性名也可以放在单元格中。例如在 `C4` 填 `cp`、`D4` 填 `h`，在 `C5` 输入以下公式，再向右和向下填充。

```excel
=EG_PROPERTY(C$4,$B$1,$B$2,$A5)
```

### 换算结果继续参与计算

`EG_VOL("mass",30%,25)` 返回 `27.7`。要将它作为另一条 EGASP 公式的浓度参数，或使用单元格的百分比格式显示，需要除以 100。

```excel
=EG_RHO("volume",EG_VOL("mass",30%,25)/100,25)
```

黏度使用 Pa·s。如果表格需要 mPa·s，可以乘以 1000，比如 `=EG_MU("volume",50%,25)*1000` 的结果约为 `3.39`。

## 错误诊断

| 显示 | 常见原因与检查 |
|---|---|
| `#NAME?` | 确认函数拼写、当前宿主已启用 `EGASP.xlam` 且允许该加载项的 VBA 运行。 |
| `#VALUE!` | 检查属性名、浓度类型、参数数量和单元格类型。入参均正确时，使用 Ribbon 上的 **EGASP → 运行诊断** 检查私有运行时和桥接 DLL。 |
| `#NUM!` | 浓度或温度超出有效区间，或该浓度的物性温区更窄。检查小数分数与百分数是否混用。 |
| `#N/A` | 数据表在该位置没有相应冰沸点或浓度换算值。 |

也可输入 `=EG_INITIALIZE()`，查看构建版本、桥接路径和基准密度，或读取加载失败原因。命令行安装版可用 `egasp --format json 25` 核对同一工况的数值。CLI JSON 中的质量和体积浓度为小数分数，例如 `0.524` 对应工作表换算结果 `52.4`。
