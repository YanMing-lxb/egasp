# WinGet 发布

包标识为 `YanMing-lxb.EGASP`。WinGet 使用正式 GitHub Release 的 Windows x64 Inno 安装器，安装范围为当前用户。

## 首版提交

1. 先完成 [正式发布与验收](release.md)。从 tag 发布页下载 EXE，并与 `verified-release` 工件中的 SHA-256 核对。
2. 使用公开 EXE 和已验收的 SHA-256 生成四个 YAML 文件：版本、安装器、默认英文（`en-US`）和简体中文（`zh-CN`）。下面的版本和哈希以实际发布为准。

```powershell
uv run --no-project python tools/release/winget.py v0.3.4 dist/winget --sha256 <验收记录的SHA256>
winget validate --manifest dist/winget/manifests/y/YanMing-lxb/EGASP/0.3.4
```

生成入口也支持 `--installer <本地 EXE>`，便于预演。正式提交前需确保公开 URL 可下载且字节相同。在支持本地清单安装的测试机上测试交互安装、静默安装和卸载。仅安装 CLI 并加入 PATH 时，用 `--silent --custom '/TASKS=clipath'`。

3. 以仓库维护者身份将生成的版本目录提交到 `microsoft/winget-pkgs`，并跟进审核。首版合并后再打开自动提交。

## 自动更新

在 egasp 仓库配置 Actions Secret `WINGET_GITHUB_TOKEN`，使用可向维护者的 `winget-pkgs` fork 写入分支并向上游提 PR 的 GitHub 凭据。设置仓库变量 `WINGET_AUTO_SUBMIT=true`。

正式 Release 晋升后，独立的 WinGet job 会下载公开 EXE，核对验收哈希，生成并归档清单，再通过微软签名的 WinGetCreate 提交 PR。同包同版本已有对应的自动 PR 或已入库时，工作流核对 URL 和哈希后跳过提交。若 fork 同步失败，在 GitHub 同步 fork 后重跑 WinGet job。
