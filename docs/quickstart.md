# 快速入门

EGASP 查询乙二醇水溶液的密度、比热容、焓、熵值、导热系数、动力黏度以及冰点、沸点，并支持质量分数和体积分数互换。

- **Excel / WPS** 用户从[安装指南](spreadsheet_setup.md)开始，公式见[工作表参考](spreadsheet_functions.md)。
- **Python** 用户需要 Python 3.15 或更新版本。在 uv 项目中运行 `uv add egasp`。用本地 wheel 验证时，将参数换成 wheel 的文件路径。
- **Windows CLI** 可随安装器安装。若在 uv 项目中使用，将下列命令的 `egasp` 改为 `uv run egasp`。

## 命令行

```powershell
egasp                               # 进入交互查询，默认 TP5
egasp 25                            # 50% 体积分数，25 °C
egasp -d sr1 25                     # 使用 SR-1 数据源
egasp -qt mass -qv 0.3 10 20 30      # 30% 质量分数，三个温度点
egasp -u K --format json 298.15      # 开尔文输入，JSON 输出
egasp --help
egasp --version
```

`-qt` 选择 `volume`（默认）或 `mass`，也可写 `v` 或 `m`。`-qv` 使用小数分数，默认 `0.5`。`-d` 选择 `tp5`（默认）或 `sr1`。`-u K` 同时指定输入温度和冰点、沸点的输出单位。若用 JSON 对接脚本，`results` 始终是数组（单温度也是单元素数组）；`units` 字段给出各项单位；相态无效或超出物性覆盖范围时对应字段输出 `null`。

## Python

```python
from egasp import compile_mixture, compile_tp5_mixture

tp5 = compile_tp5_mixture(50.0)  # 默认 TP5，体积浓度 50 vol%
print(dict(zip(tp5.property_names, tp5.evaluate(25.0)))["rho"])  # 1064.73 kg/m³

sr1 = compile_mixture(50.0, "sr1")  # SR-1，同一套接口
print(dict(zip(sr1.property_names, sr1.evaluate(25.0)))["rho"])  # 1071.11 kg/m³
```

查询多个温度、以质量分数为输入或需要读取冰点和沸点时，见 [Python API 参考](api_reference.md)。
