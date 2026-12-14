# WinGet 发布

包标识为 `YanMing-lxb.EGASP`。清单指向 GitHub Release 的 Windows x64 Inno 安装器，安装范围为当前用户。生成器输出版本、安装器、默认英文 `en-US` 和简体中文 `zh-CN` 四份 YAML。

## 本地预览

根据本地 EXE 生成预览。以下以本地 `0.4.2` 为例，目录可按实际构建结果调整。

```powershell
$version = '0.4.2'
$tag = "v$version"
$installer = "dist/egasp-$version-local/installer/egasp-$version-windows-x64.exe"
$sha = (Get-FileHash $installer -Algorithm SHA256).Hash
uv run --no-project python tools/release/winget.py $tag dist/winget-preview --sha256 $sha --installer $installer
winget validate --manifest "dist/winget-preview/manifests/y/YanMing-lxb/EGASP/$version"
```

预览验证本地 EXE 的哈希和清单格式。正式提交时，使用已验收且公开可下载的安装器重新生成清单。标签与资产的核对步骤见[发布流程](release.md)。

## 首版人工提交

1. 完成 GitHub Release 晋升，从该次运行的 `verified-release` 工件取得对应 EXE 的 SHA-256。
2. 用正式版本和验收哈希运行 `uv run --no-project python tools/release/winget.py $tag dist/winget --sha256 $sha`。生成器会下载公开 EXE 并比对哈希。用 `winget validate --manifest` 校验生成的版本目录。
3. 在测试机用 `winget install --manifest <清单目录>` 验证默认静默安装和终端安装说明，再验证交互安装和卸载。仅测试 CLI 和 PATH 时，可用 `--silent --custom '/TASKS=clipath'`。
4. 将 `manifests/y/YanMing-lxb/EGASP/<版本>/` 下四份 YAML 提交到 `microsoft/winget-pkgs`，跟进审核。首版合并后可用 `winget show --id YanMing-lxb.EGASP --exact --source winget` 检查索引。

## 后续自动更新

首版入库后，在 EGASP 仓库设置 Actions Secret `WINGET_GITHUB_TOKEN` 和变量 `WINGET_AUTO_SUBMIT=true`。凭据须能向维护者的 `winget-pkgs` fork 写入分支并向上游提 PR。之后正式发布工作流会校验公开安装器、生成双语清单并提交更新。若 fork 落后，先同步再重跑 WinGet job。
