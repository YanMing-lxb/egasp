# Python API 参考

本页适用于通过 `import egasp` 调用物性的 Python 程序。Excel / WPS 的 `EGASP(...)` 是工作表公式，参数和返回值见[表格公式参考](spreadsheet_functions.md)。命令行用法见[快速入门](quickstart.md)。

## 选择入口

| 需要计算什么 | 使用 |
|---|---|
| 固定体积分数下的密度、比热容、焓、导热系数、动力黏度 | `compile_mixture(volume_fraction)` 后调用单项方法或 `evaluate(T)` |
| 给定温度与质量分数或体积分数，一次查询全部结果 | `props(query_temp, query_type, query_value)` |
| 只查冰点、沸点，或换算质量分数与体积分数 | `fb_props(query, query_type)` |
| 已知固定浓度溶液的焓，需要反查温度 | `mixture.temperature_from_h(h)` |

浓度参数用小数分数。例如 `0.5` 表示 50%，`50` 会越界。五项温度相关物性按体积分数 0.10–0.90 查表，温度表覆盖 −35 至 125 °C。各物性的实际温区随浓度变化。冰点、沸点和浓度换算使用另一张表，输入基准对应的浓度范围约为 0–0.95。

## 固定浓度求值

`compile_mixture(concentration, temp_unit="C")` 返回一个 `CompiledEGMixture`。第一个参数是**体积分数**。温度单位可用 `"C"` 或 `"K"`，也接受大小写不敏感的 `"celsius"` 和 `"kelvin"`。相同体积分数和单位的编译结果会缓存。

```python
import numpy as np
from egasp import compile_mixture

mixture = compile_mixture(0.5)
rho = mixture.rho(25.0)                    # 1071.11 kg/m³
temps = np.array([20.0, 25.0, 30.0])
rho, cp, h, k, mu = mixture.evaluate(temps) # 每项是长度为 3 的数组
temperature = mixture.temperature_from_h(mixture.h(25.0))  # 约 25 °C

mixture_k = compile_mixture(0.5, "K")
rho_k = mixture_k.rho(298.15)              # 同一工况的密度
```

| 方法 | 输入与返回 |
|---|---|
| `rho(T)`、`cp(T)`、`h(T)`、`k(T)`、`mu(T)` | 标量返回 `float`，一维数组返回同长度的数组。按各属性自己的有效温区检查。 |
| `evaluate(T)` | 标量返回形状 `(5,)` 的数组，一维数组返回 `(5, N)`。行顺序为 **rho、cp、h、k、mu**，使用五项物性的公共温区。 |
| `temperature_from_h(h)` | 按焓反查温度，支持标量和一维数组，返回编译时所选的温度单位。输入焓须在 `hmin` 至 `hmax` 内。 |
| `drho_dT(T)`、`dcp_dT(T)`、`dh_dT(T)`、`dk_dT(T)`、`dmu_dT(T)` | 返回查询温度所在插值区间的斜率，支持标量和一维数组。单位为相应物性的单位每 K。 |

`Tmin`、`Tmax` 是该混合物五项物性的公共温区。它们和 `freezing_point`、`boiling_point` 均采用 `mixture.temp_unit`。浓度可以通过 `volume_fraction` 和 `mass_fraction` 读取，数据表中的缺值可能返回 `None`。

| 物性代码 | 物性 | 单位 |
|---|---|---|
| `rho` | 密度 | kg/m³ |
| `cp` | 比热容 | J/(kg·K) |
| `h` | 焓，相对于物性表参考点 | J/kg |
| `k` | 导热系数 | W/(m·K) |
| `mu` | 动力黏度 | Pa·s |

### 重复批量计算

`evaluate_into(T, out)` 将五项结果写入预分配的 `(5, N)` 数组。`mu_into(T, out)` 只写入黏度，输出数组长度为 `N`。同一规模反复计算时也可以复用 `PropertyWorkspace`，并通过 `workspace.rho` 等属性分别读出结果。

```python
from egasp import compile_mixture
import numpy as np

mixture = compile_mixture(0.5)
temps = np.linspace(20.0, 40.0, 100)
out = np.empty((5, temps.size), dtype=np.float64)
mixture.evaluate_into(temps, out)

workspace = mixture.make_workspace(temps.size)
mixture.update_into(temps, workspace)
# workspace.update(mixture, temps) 等效
```

## 质量分数、冰点和沸点

这三个函数可以从 `egasp` 直接导入，也可以通过 `EGASP()` 实例调用。

| 调用 | 返回 |
|---|---|
| `prop(temp, conc, egp_key, temp_unit="C")` | 给定**体积分数**与物性代码，返回一项物性。支持标量或一维温度数组。 |
| `props(query_temp, query_type="volume", query_value=0.5, temp_unit="C")` | 给定一个温度及浓度，返回九元组 **`(mass, volume, freezing, boiling, rho, cp, k, mu, h)`**。冰点、沸点与输入温度采用同一单位。 |
| `fb_props(query, query_type="volume")` | 返回 **`(mass, volume, freezing, boiling)`**。只需要浓度，冰点与沸点固定返回摄氏度。 |

`query_type` 接受 `"volume"` / `"v"` 和 `"mass"` / `"m"`。使用 `props()` 时，质量分数先换算为体积分数，再检查五项物性的体积分数范围。缺失的冰点或沸点可能返回 `None`，`fb_props()` 的浓度换算结果也可能缺值。

```python
from egasp import fb_props, props

mass, volume, freezing, boiling = fb_props(0.3, "mass")  # volume 约 0.277
mass, volume, freezing, boiling, rho, cp, k, mu, h = props(
    298.15, "mass", 0.3, temp_unit="K"
)
```

## 异常

所有库异常都继承 `EGASPError`。如果只关心越界，可以捕获 `PropertyOutOfRangeError` 并读取其 `value`、`lo`、`hi` 和 `param`。

| 异常 | 常见原因 |
|---|---|
| `PropertyOutOfRangeError` | 浓度、温度或焓超出有效范围。 |
| `InvalidInputError` | 输入温度或焓含 NaN / Inf，或单位、浓度基准、物性代码无效。 |
| `MissingPropertyDataError` | 所求物性缺少可用数据，或整张冰点、沸点数据表缺失。 |
| `CompilationError` | 编译浓度为非有限值，或物性表未通过编译检查。 |

```python
from egasp import PropertyOutOfRangeError, compile_mixture

try:
    compile_mixture(0.5).rho(150)
except PropertyOutOfRangeError as exc:
    print(f"{exc.param} {exc.value} 超出 {exc.lo}–{exc.hi}")
```
