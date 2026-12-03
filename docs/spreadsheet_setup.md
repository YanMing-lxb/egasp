# Excel / WPS 表格版

适用于 Windows x64 Excel 和支持 VBA 的 Windows x64 WPS 表格。发行页列出已验收的宿主版本。安装包同时提供 CLI，并内置私有 Python 运行时和计算依赖。没有兼容的 Office 宿主时，仍可安装并使用 CLI。

## 安装和首次计算

1. 从 [EGASP Releases](https://github.com/YanMing-lxb/egasp/releases) 下载表格安装程序 `egasp-<版本>-windows-x64.exe`。需要手动核验时，用 PowerShell 的 `Get-FileHash` 计算 SHA-256，与该版本发布工作流的 `verified-release` 工件中 `records/SHA256SUMS` 里的 EXE 条目核对。
2. 保存工作并退出所选的宿主，以及已加载 EGASP 的宿主，再运行安装程序。安装界面可选简体中文或 English。独立选择 Excel、WPS 和 PATH。「准备安装」页会按所选宿主提示首次启动、VBA 和宏信任事项。结束页分别显示 Excel/WPS 的注册结果，也可以打开双语首次使用指南。
3. 在单元格输入 `=EG_RHO("volume",50%,25)`，应得到 `1071.11`。若显示 `#NAME?`，检查加载项列表是否启用了 `EGASP.xlam`。若功能区已出现 EGASP，点「运行诊断」查看路径、版本及故障阶段。安装日志位于 `%LOCALAPPDATA%\EGASP\Logs`。

所有函数、输入范围、输出单位和示例见 [Excel / WPS 公式参考](spreadsheet_functions.md)。

## Excel 和 WPS 的首次设置

- **Excel**。重启 x64 Excel。若公式显示 `#NAME?`，打开「文件 → 选项 → 加载项」，选择「Excel 加载项 → 转到」，启用 EGASP。需要手动指定文件时，从安装目录浏览到 `addin/EGASP.xlam`。
- **WPS 表格**。使用支持 VBA 的 x64 版本。重启后到「工具 → 加载项」检查 EGASP。若没有该入口或提示缺少 VBA，确认当前版本的 VBA 能力，再运行安装器勾选 WPS。
- **受管设备**。加载项被宏策略拦截时，按组织策略核验来源并联系管理员处理。普通用户无需开启「信任对 VBA 工程对象模型的访问」。 [Microsoft 的宏信任说明](https://learn.microsoft.com/en-us/deployoffice/security/internet-macros-blocked)

## 命令行

安装后打开新终端，运行：

```powershell
egasp --version
egasp --format json 25
```

也可以从 Windows 开始菜单打开 EGASP。勾选 PATH 时，安装程序会把命令目录加入当前用户的 PATH。若同一台机器还有其他渠道安装的 EGASP，运行 `Get-Command egasp -All` 检查实际命中的命令。

## WinGet 和静默安装

先用 `winget show --id YanMing-lxb.EGASP --exact --source winget` 检查源中的版本、安装器类型与下载文件。以下 WinGet 示例适用于 **Inno Setup EXE** 安装器；拿到新版 EXE 后也可直接运行，或由管理员通过本地清单部署。若 WinGet 通过哈希校验后仍停在 Windows 的「打开文件 - 安全警告」，请先核对发行来源和版本。受管设备上如需批准，请联系管理员按组织策略部署。

```powershell
# 显示安装向导，选择 Excel、WPS 和 PATH
winget install --id YanMing-lxb.EGASP --exact --interactive

# 使用已提供新版安装器的 WinGet 清单，仅选 Excel 和 PATH
winget install --id YanMing-lxb.EGASP --exact --silent --custom '/TASKS=excel,clipath'

# 直接使用同一个 EXE，仅选 WPS，命令行仍可从开始菜单打开
.\egasp-<版本>-windows-x64.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS=wps
```

可选任务名为 `excel`、`wps` 和 `clipath`。仅需 CLI 时用 `/TASKS=clipath`。已注册 EGASP 的宿主需要退出，未使用 EGASP 且未选中的宿主可以保持打开。针对已安装的版本，用新版安装器改变任务选择时，会移除取消选择的 EGASP 注册项和由 EGASP 添加的 PATH 项。

**静默安装后**，从开始菜单打开「EGASP - Setup Guide」，或打开安装目录里的 `EGASP-First-Run.txt`。启动新终端验证 `egasp --version`，并在重新打开的选定宿主中验证示例公式。若软件尚未进入可用状态，检查 `%LOCALAPPDATA%\EGASP\Logs` 下最近的安装日志。 [WinGet 安装参数](https://learn.microsoft.com/en-us/windows/package-manager/winget/install) · [Inno Setup 任务参数](https://jrsoftware.org/inno-setup/documentation/topic_setupcmdline.htm)

## 升级与卸载

- 升级或调整安装选项前先退出宿主，再运行安装程序。后来安装了 Excel 或 WPS 时，也可以用同一个安装程序补选对应的加载项。路径固定，已指向该路径的工作簿可继续重算。若升级失败，检查日志中的恢复结果。
- 从 Windows「已安装的应用」卸载 EGASP。安装器会清理程序文件、加载项启动项、它添加的 PATH 项和 `%LOCALAPPDATA%\EGASP\Logs` 中的安装与卸载日志。用户放入安装目录的文件与工作簿保留。
