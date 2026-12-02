# Excel / WPS 桥接原型

这一阶段验证 Windows x64 的 `EG_RHO`。使用 CPython 3.15.2、仓库锁定的 NumPy，以及 Python 官网发布页的 Windows x64 嵌入包。构建脚本会检查嵌入包 SHA-256。 [Python 3.15.2](https://www.python.org/downloads/release/python-3152/)

在 MSVC x64 开发者命令提示符中运行下列命令。选择空的输出目录，保留工作区的 `.venv` 供构建脚本复制 NumPy。

```powershell
uv sync --locked --dev --offline
uv --no-config run --offline --locked --python 3.15.2 --script tools/build/spreadsheet_prototype.py --output dist/spreadsheet-test --runtime-archive <嵌入包路径>
uv --no-config run --offline --locked --python 3.15.2 --script tools/build/spreadsheet_xlam.py --output dist/spreadsheet-test/EGASP.xlam
```

生成 `.xlam` 的受控 Excel 环境需要允许访问 VBA 工程对象模型，使用加载项的机器按自身宏信任策略启用文件。构建脚本不更改这些设置。

关闭 Excel 和 WPS 表格后运行宿主检查。脚本创建两份临时试验工作簿，测试两种往返顺序，记录 1,000 条不同温度公式的五次重算中位数。测试会打开并退出对应宿主。

```powershell
uv --no-config run --offline --locked --python 3.15.2 --script tools/build/spreadsheet_host_probe.py --addin dist/spreadsheet-test/EGASP.xlam --output dist/spreadsheet-host-probe
```

手工基准使用既有 VBA 加载项，构造相同的公式范围 `B1:B1000`。公式为 `=EG_RHO("volume",0.5,25+(ROW()-1)/100)`。记录客户端版本及位数、首次调用、五次完全重算耗时，达到 5 分钟时记录超时。保留至少一份旧版工程表用于升级及链接验证。
