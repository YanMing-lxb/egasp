# 同版本发布流程

表格安装程序、CLI 便携 ZIP、wheel 和 sdist 同版验收后统一放行。旧版 7z 在 `v0.3.4` 继续作为迁移资产。WinGet 继续使用 `YanMing-lxb.EGASP` 及 CLI ZIP。

## 构建并创建候选草稿

1. 先运行 `make dryrun`。默认构建表格桥接 DLL。仅检查 CLI 和 Python 时用 `make dryrun ARGS=--no-spreadsheet`。dry run 只写 Actions 工件。
2. 核对版本与变更记录。获得发布授权后，推送与源码版本一致的 Git tag。tag 工作流构建并创建草稿，不会公开 Release 或上传 PyPI。
3. 从该 tag 的成功运行下载 `release-candidate` 和 `spreadsheet-native` 工件，分别展开到 `assets` 和 `native`。在 Office 专机检出该 tag，先确认源码、DLL ZIP 和候选清单一致。

```powershell
uv run python tools/release/manifest.py verify-native assets --native native/spreadsheet-native.zip --tag v0.3.4
Expand-Archive -LiteralPath native/spreadsheet-native.zip -DestinationPath dist/spreadsheet-release
./tools/build/spreadsheet.ps1 -Mode Office -Payload dist/spreadsheet-release -Output dist/spreadsheet-candidate
```

## 验收同一份安装包

将生成的 EXE 复制到本地 `assets`，并上传到该 tag 的**草稿**。使用下列命令从同一载荷及 EXE 生成验收模板。模板各项初始为未通过。

```powershell
uv run python tools/release/manifest.py office-template assets --native native/spreadsheet-native.zip --tag v0.3.4
```

从 GitHub 草稿下载原安装程序，在仅装 Excel、仅装 WPS、双宿主的测试环境跑验收。每个环境记录实际 x64 宿主版本。安装生命周期可使用 [自动化验收脚本](../tools/build/spreadsheet_acceptance.ps1)。再验证真实桌面启动和计算、旧表迁移及其他加载项仍可用。双宿主环境额外验证失败回退与往返保存。用下载文件的 SHA-256 确认实际受测字节，填写 `assets/office-acceptance.json`，然后将记录上传到同一草稿。

```powershell
uv run python tools/release/manifest.py verify assets --tag v0.3.4
```

受控测试环境可以使用已有 Office 专机和干净 Windows 测试机。常规 PR 工作流只在 GitHub 托管 runner 测核心与桥接。不同来源的候选报告或不同哈希的安装包必须重新验收。

## 正式发布与恢复

在 GitHub Actions 手动运行 `Release.yml`，选中同一 tag，关闭 `dry_run`。工作流复核 tag、版本、提交、文件哈希及三份宿主验收。通过后先公开草稿并发布 `SHA256SUMS`，再分别上传 PyPI 和提交 WinGet PR。

任一渠道失败时，查看该 job 的日志，修复凭据或上游状态后重跑失败 job。PyPI 会比较已存在文件的哈希，只上传缺失文件。WinGet 会查找相同包 ID 和版本的已开启或已合并 PR。发现不同字节时停在校验阶段，降级或缺陷修复使用新版本。 [WinGet 排障](winget_publish.md)

PyPI Trusted Publishing 保留 `Release.yml` 与部署环境 `pypi-egasp`。创建草稿、上传草稿验收文件、正式晋升分开操作。草稿与发布都绑定 tag，避免验证通过后重新构建或替换安装程序。
