# Excel / WPS 表格版

适用于 Windows x64 Excel 和支持 VBA 的 Windows x64 WPS 表格。发行页列出已验收的宿主版本。安装包内置私有 Python 运行时和计算依赖。

## 安装和首次计算

1. 从 [EGASP Releases](https://github.com/YanMing-lxb/egasp/releases) 下载表格安装程序。用 PowerShell 的 `Get-FileHash` 计算 SHA-256，与同版本的 `SHA256SUMS` 核对。
2. 保存工作并退出 Excel 和 WPS，再运行安装程序。结束页会列出已注册的宿主。启动其中一个宿主，按该宿主或组织的信任规则启用加载项。
3. 在单元格输入 `=EG_RHO("volume",50%,25)`，应得到 `1071.11`。若显示 `#NAME?`，检查加载项列表是否启用了 `EGASP.xlam)。若功能区已出现 EGASP，点「运行诊断」查看路径、版本及故障阶段。安装日志位于 `%LOCALAPPDATA%\EGASP\Logs`。

## 升级、卸载与迁移

- 升级时先退出宿主，再用新版安装程序覆盖安装。路径固定，已指向该路径的工作簿可继续重算。若升级失败，检查日志中的恢复结果。
- 从 Windows「已安装的应用」卸载 EGASP Spreadsheet。安装器按自身文件清单清理，并移除登记的启动项。用户放入安装目录的文件与工作簿保留。
- 旧工作簿引用 `EGASP Addin.xlam` 或其他位置的 `EGASP.xlam` 时，打开工作簿，选择「EGASP → 更新工作簿链接」，重算并保存，随后关闭并重开验证。若需要旧 EXE 路线，见 [旧版 VBA 加载项](legacy_spreadsheet.md)。

不要把安装器的 Excel VBA 工程访问要求用于普通用户机器。只有从源码生成 `.xlam` 的受控 Office 构建环境需要该权限。 [Microsoft 的加载项信任说明](https://learn.microsoft.com/en-us/deployoffice/security/internet-macros-blocked)
