# 工作表统一公式设计

Excel 与 WPS 共用 `EGASP(hOut, basis, conc, [temp], [unit])`。借鉴 REFPROP 通用函数的物性代码写法，`hOut` 选输出物性，`basis` 选浓度基准，温度固定作为另一个状态变量。输入与输出共用 `mf`、`vf` 代码和小数分数表示，浓度换算结果可直接用于下一条公式。

查询 `tf`、`tb`、`mf`、`vf` 时，温度参数可省略。用户显式给出温度时，仍按所选单位检查范围。冰点和沸点随单位输出，浓度分数的返回值独立于温度单位。

公式示例见[工作表公式参考](spreadsheet_functions.md)，完整代码表和错误含义见[表格帮助](EGASP-Spreadsheet-Help.html)。
