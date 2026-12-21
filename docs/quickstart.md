# 快速入门

EGASP 查询乙二醇水溶液的密度、比热容、导热系数、动力黏度、比焓、比熵以及冰点、沸点，并支持质量分数和体积分数互换。

- **Excel / WPS** 用户从[安装指南](spreadsheet_setup.md)开始，公式见[工作表参考](spreadsheet_functions.md)。
- **Python** 用户需要 Python 3.15 或更新版本。标量单物性与状态查询只依赖标准库，`uv add egasp` 即可；多物性/数组/批量查询需要 numpy，请用 `uv add "egasp[array]"`。用本地 wheel 验证时，将参数换成 wheel 的文件路径。
- **Windows CLI** 可随安装器安装。若在 uv 项目中使用，将下列命令的 `egasp` 改为 `uv run egasp`。

## 命令行

```powershell
egasp                               # 进入交互查询
egasp 25                            # 50% 体积分数，25 °C
egasp -qt mass -qv 0.3 10 20 30      # 30% 质量分数，三个温度点
egasp -u K --format json 298.15      # 开尔文输入，JSON 输出
egasp starccm 0.5                    # 导出 STAR-CCM+ Table(T) 物性表（K，rho/cp/k/mu）
egasp ccm                            # 别名，默认体积分数 0.5 → egw50.csv
egasp --help
egasp --version
```

`starccm`（别名 `ccm`）子命令接收体积分数（0–1 小数，省略时默认 `0.5`），默认生成 `egw<百分比>.csv`（如 `egw50.csv`），也可用 `-o` 指定路径；温度列为 `T_K`，物性列固定为 `rho,cp,k,mu`，均匀网格步长不超过 0.25 K 且覆盖该浓度的 `valid_range`，支持 STAR-CCM+ 的 Cubic Interpolation。成功后终端会打印导出摘要与「STAR-CCM+ 设置」教程。网格设计、精度与 STAR-CCM+ 设置步骤见[STAR-CCM+ 物性表导出](starccm.md)。

`-qt` 选择 `volume`（默认）或 `mass`，也可写 `v` 或 `m`。`-qv` 使用小数分数，默认 `0.5`。`-u K` 同时指定输入温度和温度类字段的输出单位；省略温度时默认 25 °C（K 模式 298.15 K），与 Excel 一致。若用 JSON 对接脚本，顶层带 `schema_version: 2`，`results` 始终是数组（单温度也是单元素数组），每条记录字段顺序为 `temperature, phase_status, mass, volume, valid_min, valid_max, freezing_point, boiling_point, rho, cp, k, mu, h, s`；`units` 字段给出各项单位；数值保留双精度原值不做十进制舍入；相态无效或超出物性覆盖范围时六物性字段输出 `null`。`--format json` 出错时 stdout 为空，stderr 输出 `{"error":{"code","message"}}`。退出码约定：0 成功、1 输入/范围错误、2 命令行用法错误、3 内部错误、130 中断。交互模式会先询问温度单位（C/K）。

## Python

```python
from egasp import Mixture, PhaseStatus

mix = Mixture(0.5)                    # 体积浓度 50 vol%，°C，数据集 tp5
print(mix.property("rho", 25.0))      # 1064.73 kg/m³，标量返回 float，不需要 numpy
st = mix.state(T=25.0)                # 完整 State（含 phase_status 与六物性）
print(st.phase_status is PhaseStatus.SINGLE_PHASE, st.derived()["pr"])
print(mix.temperature(h=st.h))        # T/h/s 统一坐标反解
rows = mix.properties([0.0, 25.0])    # 多物性数组查询需要 numpy，返回 (6, 2)
print(mix.in_valid_range(25.0), mix.freezing_point, mix.boiling_point)
```

六物性规范顺序为 `rho, cp, k, mu, h, s`。数组/多物性查询需要 numpy（`uv add "egasp[array]"`）。查询多个温度、以质量分数为输入或需要读取冰点和沸点时，见 [Python API 参考](api_reference.md)；精度包线与已知薄弱角见[精度包线](accuracy.md)。