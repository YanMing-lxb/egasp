# 同版本发布流程

GitHub Release 上传 `egasp-<版本>.tar.gz`、`egasp-<版本>-py3-none-any.whl` 和 `egasp-<版本>-windows-x64.exe`。GitHub 会按 tag 自动提供 Source code ZIP 和 TAR。PyPI 接收同一次构建的 sdist 与 wheel。

## 构建并创建草稿

1. 运行 `make dryrun`，演练 Python 分发包构建、Windows 安装器构建和无 Office 安装验收。只构建 Python 分发包时，用 `make dryrun ARGS=--no-spreadsheet`。演练只写 Actions 工件。
2. 核对源码版本与变更记录。获得发布授权后推送对应 tag。Release 工作流使用托管 runner 构建，确认安装器通过静默安装、CLI 查询、覆盖安装和卸载后，将三个产物放入草稿。
3. 记下该 tag 成功运行的 ID，下载该运行的 `release-candidate` 工件到 `records`，从该 tag 的 GitHub 草稿下载三个资产到 `assets`。候选记录和 SHA-256 校验和随 Actions 工件保存。

从同一 tag 检出源码，用候选记录生成验收模板。模板的检查项初始为未通过。

```powershell
uv run --no-project python tools/release/manifest.py office-template assets --records records --tag v0.3.4
```

## 验收同一份安装器

在仅装 Excel、仅装 WPS 和双宿主环境测试从草稿下载的同一份 EXE，记录每个实际使用的 x64 宿主版本。安装生命周期可以使用 [自动化验收脚本](../tools/build/spreadsheet_acceptance.ps1)。在真实桌面验证重启加载、工作表公式、Ribbon、CLI 和其他加载项。双宿主额外测试安装失败回退、选择矩阵和往返保存。

填写 `records/office-acceptance.json` 后，核对版本、提交、三份资产的哈希和验收项。

```powershell
uv run --no-project python tools/release/manifest.py verify assets --records records --tag v0.3.4
```

## 晋升与恢复

获得发布授权后，在 GitHub Actions 运行 `Release.yml`，选择同一 tag，关闭 `dry_run`，填写构建运行 ID 和验收 JSON。也可以用 GitHub CLI，从本地文件读取验收记录。

```powershell
gh workflow run Release.yml --ref v0.3.4 -f dry_run=false -f candidate_run_id=123456 -F 'office_acceptance=@records/office-acceptance.json'
```

工作流复核候选来源、提交、tag、草稿资产集合、哈希和验收结果，通过后公开草稿，并将校验和与验收记录放入该晋升运行的 `verified-release` 工件。随后 PyPI 和已启用的 WinGet 分别执行发布。PyPI Trusted Publishing 使用 `Release.yml` 和 `pypi-egasp` 环境。WinGet 的首版人工提交与后续自动化见 [WinGet 发布](winget_publish.md)。

任一发布渠道失败时，查看该 job 日志并重跑失败 job。PyPI 校验已有文件的哈希，只上传缺失文件。再次晋升已经公开的版本会复核同一份文件。若发现哈希冲突，先保留现有草稿与证据并检查来源。候选工件受仓库 Actions 保留期约束，验收完成后应在过期前晋升。
