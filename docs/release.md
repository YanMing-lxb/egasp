# 发布流程

GitHub Release 分发同一次构建的 Windows x64 安装器、wheel 和源码包。PyPI 接收其中的两个 Python 分发包，WinGet 引用公开的 Windows 安装器。

数据包目前标记为 `private_use_only`。`Release.yml` 的公开发布作业会在提升草稿前强制执行 `uv run python tools/build/check_data_policy.py --public`；本地预检也可手动运行同一命令。若返回非零，必须先取得再分发授权，或按[数据分发口径](data_policy.md)把数据移出公开载荷。

## 1. 创建候选草稿

1. 运行 `make dryrun`。这会演练构建和无 Office 环境的安装验收，并生成 Actions 工件。只构建 Python 分发包时，用 `make dryrun ARGS=--no-spreadsheet`。
2. 确认源码版本和提交。用 `git ls-remote origin refs/tags/v<版本>` 检查远端标签。标签已指向其他提交时，先解决版本冲突。确认可发布后运行 `make upload`，标签触发的工作流会构建并创建 GitHub Release 草稿；草稿正文由 `tools/release/changelog_notes.py` 从 `CHANGELOG.md` 对应版本章节生成。
3. 记下成功运行的 ID，将该次运行的 `release-candidate` 工件下载到 `records`，将草稿的三个资产下载到 `assets`。从同一标签检出源码后生成验收模板。

```powershell
$tag = git describe --tags --exact-match HEAD
uv run --no-project python tools/release/manifest.py office-template assets --records records --tag $tag
```

## 2. 验收候选

用草稿中的同一份 EXE 完成 Excel 单装、WPS 单装和双宿主三组验收，记录实际使用的 x64 宿主版本及各项结果。测试命令见[加载项构建与验收](spreadsheet_build.md)。

```powershell
uv run --no-project python tools/release/manifest.py verify assets --records records --tag $tag
```

## 3. 晋升并核对发布结果

获得发布授权后，在 GitHub Actions 打开 `Release.yml`，选择同一标签，关闭 `dry_run`，填入候选运行 ID 和 `records/office-acceptance.json` 的内容。工作流会复核提交、安装器哈希及验收结果，然后公开草稿。发布证据保存在这次运行的 `verified-release` 工件中。

PyPI 使用 `pypi-egasp` 环境的可信发布。WinGet 首版走[人工提交](winget_publish.md)。失败时查看对应 job 的日志并重跑失败 job。若现有资产哈希与候选不一致，先核对来源和标签指向。候选工件有保留期，请在工件过期前完成晋升。
