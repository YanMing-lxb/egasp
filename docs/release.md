# 发布流程

GitHub Release 分发同一次构建的 Windows x64 安装器、wheel 和源码包。PyPI 接收其中的两个 Python 分发包。

## 1. 创建候选草稿

1. 运行 `just dryrun`。这会演练构建和无 Office 环境的安装验收，并生成 Actions 工件。只构建 Python 分发包时，用 `just dryrun --no-spreadsheet`。
2. 确认源码版本和提交。用 `git ls-remote origin refs/tags/v<版本>` 检查远端标签。标签已指向其他提交时，先解决版本冲突。确认可发布后运行 `just upload`（会先显示中文发布引导，输入 `y`/`yes` 确认，输入 `n` 或直接回车取消并正常退出；非交互环境可直接运行 `uv run --locked python tools/release/upload.py`），标签触发的工作流会构建并创建 GitHub Release 草稿；草稿正文由 `tools/release/changelog_notes.py` 从 `CHANGELOG.md` 对应版本章节生成。
3. `just upload` 推送标签后会**自动等待标签构建结果**（失败时给出运行链接与失败 job，可加 `--no-wait` 立即返回）；构建成功后运行 `just download`（需要 `gh` 已登录，且当前 `HEAD` 正好位于本地版本标签上）。脚本会自动定位该标签的成功运行（若构建仍在排队或运行中会自动等待直到出结果，可加 `--no-wait` 或 `--run-id <ID>` 跳过等待/指定运行），把 `release-candidate` 工件下载到 `records/`、草稿的三个资产下载到 `assets/`，校验 SHA-256，记录 `records/candidate-run.json` 并生成 `records/office-acceptance.json` 验收模板。为避免覆盖已填写的验收记录，`records/` 或 `assets/` 非空时会拒绝执行；确认放弃旧记录时可运行 `just clean` 一并清理这两个目录（同时清理 `dist/`、`build/` 与各类缓存）。
4. 每个发布命令结束时都会按成功/失败给出下一步指引。中途失败或想放弃本次发布，可运行 `just rollback`（附加 `--check` 只检查，`--yes` 跳过确认）：它会先列出将删除的内容并二次确认，然后删除 GitHub 未公开的草稿 Release、远端标签和本地标签；Release 已公开时会拒绝删除，也不会改动 `main` 分支提交、Actions 运行记录以及本地 `records/`、`assets/`。

## 2. 验收候选

用草稿中的同一份 EXE 完成 Excel 单装、WPS 单装和双宿主三组验收，把实际使用的 x64 宿主版本及各项结果填入 `records/office-acceptance.json`。测试命令见[加载项构建与验收](spreadsheet_build.md)。

如需先本地核对哈希与验收结构，可运行：

```powershell
$tag = git describe --tags --exact-match HEAD
uv run --no-project python tools/release/manifest.py verify assets --records records --tag $tag
```

## 3. 晋升并核对发布结果

确认验收记录填写完整后运行 `just promote`（输出中文引导，输入 `y`/`yes` 确认，输入 `n` 或直接回车取消并正常退出）。脚本会先复核本地候选资产、候选运行和 `records/office-acceptance.json`，再触发 `Release.yml` 的 `workflow_dispatch`（`dry_run=false`、传入候选运行 ID 与验收 JSON），并跟踪运行结果。工作流会复核提交、安装器哈希及验收结果，然后公开草稿并发布到 PyPI；发布证据保存在这次运行的 `verified-release` 工件中。可用 `just promote --no-watch` 只触发不跟踪，或加 `--interval <秒>` 调整轮询间隔。

晋升运行也可以按原方式在 GitHub Actions 打开 `Release.yml` 手动填写同样输入。PyPI 使用 `pypi-egasp` 环境的可信发布。失败时查看对应 job 的日志并重跑失败 job。若现有资产哈希与候选不一致，先核对来源和标签指向。候选工件有保留期，请在工件过期前完成晋升。
