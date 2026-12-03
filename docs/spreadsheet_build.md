# Excel / WPS 加载项构建与验收

## 构建

Windows 构建机需要 MSVC x64、CPython 3.15.2、uv 和 Inno Setup 6.5+（`ISCC.exe` 在 PATH 中）。构建使用锁定的运行依赖和 Python 官方 x64 嵌入包。已有且通过 SHA-256 校验的 ZIP 可放入 `downloads/`，或通过 `ARCHIVE=...` 指定。离线构建需要本机已有嵌入 ZIP 和依赖缓存。

```powershell
make build
make build 'ARGS=-Offline'
```

构建会生成私有运行时、`egasp_bridge.dll`、`EGASP.xlam` 和离线双语表格帮助。安装器及其 SHA-256 文件默认写入 `dist/`。若只需重新生成加载项与安装器，复用同一版本且与源码匹配的桥接载荷。

```powershell
make build 'ARGS=-Mode Installer -Payload <载荷目录>'
```

VBA 和功能区 XML 位于 `addin/`，表格帮助来源于 `docs/EGASP-Spreadsheet-Help.html`。安装器使用仓库内的[简体中文语言文件](../tools/build/LICENSE-ChineseSimplified.txt)。

## 宿主与安装验收

关闭 Excel 和 WPS 后，使用构建产物检查公式和工作簿往返。脚本分别按 Excel → WPS → Excel 和 WPS → Excel → WPS 的顺序打开、计算并保存工作簿，同时报告 1,000 条公式的重算耗时。

```powershell
$payload = 'dist/spreadsheet-build-替换为构建输出中的目录后缀'
uv --no-config run --offline --locked --python 3.15.2 --script tools/build/spreadsheet_host_probe.py --addin "$payload/EGASP.xlam" --output dist/spreadsheet-host-probe
```

安装测试使用没有现有 EGASP 安装的测试账户。按实际环境选择 `excel-only`、`wps-only`、`both` 或 `cli-only`。双宿主环境可额外验证任务选择矩阵和 Excel 启动项复用。

```powershell
./tools/build/spreadsheet_acceptance.ps1 -Installer <候选安装程序> -Profile both -SelectionMatrix -ExcelRegistrationReuse -Output dist/acceptance-both
```

发布前还要用草稿中的同一份 EXE，在真实桌面检查宿主重启后加载、公式计算、**EGASP → 表格帮助** 的离线打开和双语切换，以及已有加载项的运行。若测试机安装 32 位 Excel 或 WPS，检查交互安装显示对应宿主名称，静默安装记录结果并继续部署 CLI。验收记录与版本核对见[发布流程](release.md)。
