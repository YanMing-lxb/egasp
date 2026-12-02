# CLI 与 Python 快速入门

## v0.3.0 新 API 快速上手

> EGASP 在 v0.3.0 引入了全新的高性能物性内核 — `compile_mixture()` + `CompiledEGMixture`，面向热网络求解器、批量数组计算等场景。legacy API（`prop()` / `props()`）数值兼容 100% 委托新内核。

### 批量数组求值（推荐）

```python
import numpy as np
from egasp import compile_mixture

# 一次性编译固定浓度的物性表（LRU 缓存，重复调用零开销）
cm = compile_mixture(0.5)   # 体积浓度 50%

# 5000 温度点一次拿到五属性 → (5, 5000)，0.26 ms 完成
temps = np.linspace(-30, 120, 5000)
rho, cp, h, k, mu = cm.evaluate(temps)

# 单属性快捷方法（各自独立有效域）
rho_arr = cm.rho(temps)
mu_arr  = cm.mu(temps)      # 单位 Pa·s

# 焓值反解（h → T）
T_back = cm.temperature_from_h(191045.0)   # ≈ 25.0°C

# 开尔文查询（数值求解器常用）— 编译期烘焙偏移，热路径零额外开销
cm_k = compile_mixture(0.5, temp_unit="K")
rho_k = cm_k.rho(298.15)                    # 25°C = 298.15 K
T_from_h = cm_k.temperature_from_h(191045.0)  # ≈ 298.15 K

# 热网络求解器：预分配 + 原地写入
ws = cm.make_workspace(n_edges=5000)
for iteration in range(10000):
    cm.update_into(T_iter, ws)   # ws.rho / ws.h / ... 原地更新
```

### Legacy API 兼容

```python
import egasp

eg = egasp.EGASP()
rho = eg.prop(25.0, 0.5, "rho")          # 完全委托新内核
rho_arr = eg.prop(np.array([20, 30, 40]), 0.5, "rho")
mass, vol, freez, boil, rho, cp, k, mu, h = eg.props(25.0, "volume", 0.5)
# legacy vs compiled max rel diff ≤ 4.5e-16
```

### 异常处理

新内核在数据缺失 / 超范围 / NaN 时 **raise 明确异常**（不再 `sys.exit` 或返回 None）：

```python
try:
    cm = compile_mixture(0.05)          # 浓度越界
except egasp.PropertyOutOfRangeError as e:
    print(f"浓度 {e.query} 超出 [{e.lo}, {e.hi}]")

try:
    cm.evaluate(np.nan)
except egasp.InvalidInputError:
    print("温度含 NaN")
```

### 性能

| 场景 | 耗时 |
|---|---|
| `import egasp` | **< 10 ms** |
| `compile_mixture(0.5)` 首次 | ~2-5 ms |
| `compile_mixture(0.5)` 再次（LRU） | < 1 μs |
| `evaluate(5000 温度点)` × 100 次 | **0.26 ms avg** |

> [完整 API 参考](api_reference.md) · [重构技术细节](refactoring_report.md)

## 命令行使用

### 基本用法

#### 1. 单温度查询

```bash
# 查询体积浓度 50%，温度 25°C 时的物性参数
egasp 25

# 指定浓度查询
egasp -qt mass -qv 0.5 25
```

#### 2. 多温度查询

```bash
# 一次性查询多个温度值
egasp -qt volume -qv 0.5 20 30 40 50
```

#### 3. 开尔文单位与机器可读输出

```bash
# 温度按开尔文输入（298.15 K = 25°C），冰点/沸点同步以 K 输出
egasp -u K 25

# JSON 结构化输出，便于脚本/管道解析
egasp --format json 25
```

#### 4. 参数说明

| 参数 | 说明 | 默认值 |
|-----|------|--------|
| `-qt`, `--query-type` | 浓度类型：`volume`/`v` 体积浓度（默认）/ `mass`/`m` 质量浓度 | `volume` |
| `-qv`, `--query-value` | 浓度值（**小数分数** 0.1~0.9，0.5 即 50%） | `0.5` |
| `-u`, `--unit` | 温度单位：`C` 摄氏度（默认）/ `K` 开尔文，大小写不敏感；冰点/沸点随单位切换 | `C` |
| `--format` | 输出格式：`table` 终端表格 / `json` 结构化数据，便于脚本解析 | `table` |
| `--verbose`, `-v` | 输出 DEBUG/INFO 详细日志 | 关闭 |
| `--excel` | 转入 Excel/WPS 子进程旁路，旁路参数见该模式下 `-h` | 关闭 |
| `--version`, `-V` | 打印版本号并退出 | - |
| `query_temp` | 查询温度，可传多个；单温度出双栏表，多温度出多温度表（°C -35~125，K 模式 238.15~398.15） | - |

#### 5. 交互式模式

不带参数直接运行可进入交互式输入模式：

```bash
egasp
```

#### 6. 查看帮助

```bash
egasp -h
```

#### 7. 查看版本

```bash
egasp --version   # 或 egasp -V
```
