# Excel / WPS 加载项构建与验收

表格加载项使用 CPython 3.15.2、仓库锁定的 NumPy，以及 Python 官网发布页的 Windows x64 嵌入包。构建脚本会检查嵌入包 SHA-256。 [Python 3.15.2](https://www.python.org/downloads/release/python-3152/)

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

本地候选安装包需要 Inno Setup。构建会核对运行时、DLL、VBA 工程、Ribbon 和项目版本。

```powershell
uv run --offline python tools/build/spreadsheet_candidate.py --payload dist/spreadsheet-test --output dist/spreadsheet-candidate
```

GitHub Release 工作流使用 `dry_run=true` 和 `spreadsheet=true` 生成候选。受控运行器需要 `egasp-spreadsheet` 标签，并在可启动 Excel 和 WPS 的 Windows 用户会话中运行。该用户应已配置 VBA 工程访问权限，Inno Setup 应位于运行器进程的 PATH 中。

已在 Excel x64 `16.0.20625.20142` 和 WPS x64 `12.1.0.29670` 验证全部工作表公式、两种往返保存顺序和正常桌面启动。1,000 条不同公式的热重算中位数约为 Excel 22 ms、WPS 45–54 ms。旧版 Excel 首次查询约 0.76 秒，1,000 条公式的首次重算超过 5 分钟停止，因此没有旧版热重算的同口径数据。

工作簿仍引用旧的 `EGASP Addin.xlam` 或其他位置的 `EGASP.xlam` 时，可在工作簿打开后选「EGASP → 更新工作簿链接」，重算并保存工作簿。已用旧版生成的工作簿在 Excel 和 WPS 验证迁移。

本地双宿主共存验收已通过正常启动注册、覆盖升级、WPS 注册冲突触发的安装回退、卸载及重装。最终安装包在安装目录运行完整往返测试，也清理了测试载荷和两边的启动注册。发布前还需在 Excel 单独安装、WPS 单独安装的干净环境复验，并验证经 GitHub 下载后的首次启用流程。
