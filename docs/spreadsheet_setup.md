# Excel / WPS 安装指南

安装包适用于 Windows x64，包含表格加载项、离线帮助和命令行工具。表格加载项需要 x64 Excel 或支持 VBA 的 x64 WPS 表格。安装向导检测到 32 位 Excel 或 WPS 时会列出相关软件，CLI 和其他兼容宿主仍可继续安装。静默安装会将检测结果写入日志。

## 安装并验证

1. 从 [GitHub Releases](https://github.com/YanMing-lxb/egasp/releases) 下载 `egasp-<版本>-windows-x64.exe`。手动核验时，用 `Get-FileHash` 与该版本晋升运行的 `verified-release` 工件中的 `SHA256SUMS` 比对。
2. 保存工作并退出准备使用 EGASP 的宿主，以及已加载 EGASP 的宿主。运行安装器，分别选择 Excel、WPS 和是否将 CLI 加入当前用户的 PATH。
3. 重启表格软件，在单元格输入 `=EGASP("rho","vf",50%,25)`，预期结果为 `1064.73`。在功能区选择 **EGASP → 表格帮助** 打开离线双语指南。也可直接打开安装目录中的 `addin/EGASP-Spreadsheet-Help.html`。

若公式显示 `#NAME?`，请确认 `EGASP.xlam` 已启用。

| 宿主 | 加载项入口 |
|---|---|
| Excel | 文件 → 选项 → 加载项 → Excel 加载项 → 转到 |
| WPS 表格 | 工具 → 加载项。找不到入口时，确认当前 WPS 版本支持 VBA。 |

需要手动指定时，在加载项对话框浏览到安装目录下的 `addin/EGASP.xlam`。宏受阻时按组织信任策略核对来源。安装问题可查看 `%LOCALAPPDATA%\EGASP\Logs`，公式用法见[工作表参考](spreadsheet_functions.md)。

## 命令行和静默安装

勾选 PATH 后，在新终端运行 `egasp --version` 验证。也可以从开始菜单打开 EGASP 或运行安装目录中的 `addin/egasp.exe`。查到多个同名命令时，用 `Get-Command egasp -All` 确认路径。

入库后，WinGet 默认静默安装，在终端显示下载进度和安装说明。需要选择安装任务时可使用 `--interactive` 打开向导。安装器在静默模式下将本机的宿主配置和检测结果写入日志。

```powershell
# 入库后，默认静默安装
winget install --id YanMing-lxb.EGASP --exact

# 入库后，使用 WinGet 打开交互安装向导
winget install --id YanMing-lxb.EGASP --exact --interactive

# 使用本地 EXE，仅静默安装 WPS 加载项
.\egasp-<版本>-windows-x64.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS=wps
```

安装任务名为 `excel`、`wps` 和 `clipath`。仅需 CLI 并加入 PATH 时使用 `/TASKS=clipath`。静默安装后，可从开始菜单的 **EGASP - Setup Guide** 查看安装后说明。

## 升级与卸载

升级或改选安装任务前，先退出已加载 EGASP 的宿主。覆盖安装会更新已安装文件，并清理取消选择的 EGASP 启动项和 PATH 项。若升级失败，可从安装日志查看回退结果。

卸载时，在 Windows「已安装的应用」找到 EGASP。卸载会清理程序、离线表格帮助、注册项、由 EGASP 添加的 PATH 项和安装日志。用户工作簿与放入安装目录的个人文件保留。
