# Excel / WPS 加载项构建与验收

表格加载项使用 CPython 3.15.2、仓库锁定的 NumPy，以及 Python 官网发布页的 Windows x64 嵌入包。构建脚本会检查嵌入包 SHA-256。 [Python 3.15.2](https://www.python.org/downloads/release/python-3152/)

Windows 构建机需要 MSVC x64 和 Inno Setup 6.5 或以上（`ISCC.exe` 在 PATH 中）。加载项由 uv 锁定的 pyOpenVBA 从源码生成，构建机无需安装 Excel 或 WPS。`make build` 自动同步锁定的运行依赖，并从 uv 项目环境复制私有运行时所需的包。首次构建从 Python 官网获取嵌入 ZIP，通过 SHA-256 校验后保存在 `downloads/`，后续构建复用。可以用 `ARCHIVE=...` 指定现有 ZIP。

简体中文语言文件来自固定版本的 [Inno Setup 简体中文翻译](https://github.com/kira-96/Inno-Setup-Chinese-Simplified-Translation/tree/1ff90acc4ed4aee82b1cda43253243deee3daed4)，随构建源码提供，许可证见 [MIT 授权](../tools/build/LICENSE-ChineseSimplified.txt)。

pyOpenVBA 在 `pyproject.toml` 的 `dev` 开发依赖中声明版本下限。本地和 CI 打包只读取这条声明，由 uv 在独立环境解析 pyOpenVBA。首次离线构建需预先缓存该依赖。

```powershell
make build
```

构建生成 CFFI 桥接、私有运行时、`EGASP.xlam`、安装程序及其 SHA-256。安装程序 `egasp-<版本>-windows-x64.exe` 及其 SHA-256 文件默认放在 `dist/` 根目录。运行 `make release-build` 时，wheel 和 sdist 也生成在同一目录。载荷目录在 `dist` 下自动创建并打印，也可以通过 `ARGS` 传入 `-Payload` 指定空目录或用 `-Output` 更改安装程序的输出目录。

已有嵌入 ZIP 时，可用 `make build 'ARGS=-Offline'` 构建。已锁定的构建依赖也需在本机可用。

`addin/` 存放 VBA 模块和功能区 XML。已有桥接载荷时，可用 `make build 'ARGS=-Mode Installer -Payload <载荷目录>'` 重试打包。脚本会重新生成 XLAM，成功后替换已有文件。实际使用加载项的机器按自身宏信任策略启用文件。

关闭 Excel 和 WPS 表格后运行宿主检查。脚本创建两份临时试验工作簿，测试两种往返顺序，记录 1,000 条不同温度公式的五次重算中位数。测试会打开并退出对应宿主。

```powershell
$payload = 'dist/spreadsheet-build-替换为构建输出中的目录后缀'
uv --no-config run --offline --locked --python 3.15.2 --script tools/build/spreadsheet_host_probe.py --addin "$payload/EGASP.xlam" --output dist/spreadsheet-host-probe
```

手工基准使用新建工作簿，构造公式范围 `B1:B1000`。公式为 `=EG_RHO("volume",0.5,25+(ROW()-1)/100)`。记录宿主版本、位数、首次调用和五次完全重算耗时。

安装程序生命周期测试在无现有 EGASP 安装的测试账户运行。双宿主选项矩阵还验证 Excel 单选、WPS 单选、仅 CLI，以及 PATH 的增加和移除。使用干净的 Excel 测试配置验证已有启动项的复用与缺失启动项的自动修复。`-Profile` 可取 `excel-only`、`wps-only`、`both` 或 `cli-only`，与测试机上的宿主匹配。

```powershell
./tools/build/spreadsheet_acceptance.ps1 -Installer <候选安装程序> -Profile both -SelectionMatrix -ExcelRegistrationReuse -Output dist/acceptance-both
```

交互检查使用简体中文和 English 各走一遍任务选择页、准备安装页和完成页。只选 Excel 时准备页显示 Excel 的首次运行提示，只选 WPS 时显示 VBA 和 WPS 的加载项入口，只选 CLI 时完成页提供终端验证命令。核对开始菜单的首次使用指南以及卸载后的清理。静默验收脚本同时检查安装器日志中的 `EGASP-GUIDANCE` 记录、指南文本、快捷方式和卸载结果。日志使用「准备安装」页同一套提示，按已选任务和安装语言输出。

GitHub 托管 runner 生成完整安装器并跑无 Office 的安装验收。Excel 和 WPS 测试机使用从同一候选草稿下载的 EXE，按 [正式发布流程](release.md) 核对哈希并记录验收。

已在 Excel x64 `16.0.20625.20142` 和 WPS x64 `12.1.0.29670` 验证全部工作表公式、两种往返保存顺序和正常桌面启动。1,000 条不同公式的热重算中位数约为 Excel 22 ms、WPS 45–54 ms。

本地双宿主共存验收已通过正常启动注册、覆盖升级、WPS 注册冲突触发的安装回退、卸载及重装。最终安装包在安装目录运行完整往返测试，也清理了测试载荷和两边的启动注册。发布前还需在 Excel 单独安装、WPS 单独安装的干净环境复验，并验证经 GitHub 下载后的首次启用流程。
