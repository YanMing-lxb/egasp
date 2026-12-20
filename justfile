# ==============================================================================
# egasp justfile - 项目构建与开发自动化脚本
# ==============================================================================
# 使用方法：just <目标>
# 示例：
#   just build        构建 Excel/WPS 安装程序（可追加 -Offline / -Archive <zip> 等脚本参数）
#   just clean        清理所有构建产物
#   just whl          构建 wheel 和 sdist 分发包
#   just              显示所有可用目标及说明
# ==============================================================================

# 固定官方 PyPI 索引：避免本机镜像环境变量导致 uv 锁文件误判
export UV_DEFAULT_INDEX := "https://pypi.org/simple"

# Windows 下统一用 PowerShell 执行 recipe
set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-Command"]

# 显示所有可用目标及说明（默认目标）
default:
    @just --list

# 兼容 make 习惯：just help 等同于 just
alias help := default

# ------------------------------------------------------------------------------
# 构建相关目标
# ------------------------------------------------------------------------------

# 构建 Excel/WPS 安装程序（透传脚本参数，如：just build -Offline；-Archive <zip> 覆盖默认嵌入包）
build *args:
    @powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "tools/build/spreadsheet.ps1" {{ args }}

# 使用 Inkscape 和 Pillow 重生成透明 PNG 和多尺寸 Windows ICO（手动操作；打包使用现成的 ICO）
icon:
    @uv run --locked python ./tools/build/generate_icon.py

# 构建 Python 分发包（wheel 和 sdist，保留 dist 中已有构建产物）
whl:
    uv build --out-dir dist

# 安装当前源码版本的本地 wheel（附加 --check 只检查文件，如：just inswhl --check）
inswhl *args:
    @uv run --no-project python ./tools/release/inswhl.py {{ args }}

# 生成并打开查询面板离线交互预览（附加 --no-open 只生成不打开，如：just preview --no-open）
preview *args:
    @uv run --no-sync python ./tools/build/preview_query_panel.py {{ args }}

# ------------------------------------------------------------------------------
# 清理与组合目标
# ------------------------------------------------------------------------------

# 清理 dist/build、egg-info 与 pytest/ruff/__pycache__ 缓存
clean:
    @uv run --locked python ./tools/build/clean.py

# 构建 Windows 安装程序及 Python 分发包
release-build: build whl

# ------------------------------------------------------------------------------
# 发布相关目标
# ------------------------------------------------------------------------------
# 发布顺序：
#   1) git push origin main                  本地 HEAD 必须与 origin/main 一致
#   2) just dryrun                           远端演练构建与无 Office 验收（不发布）
#   3) just upload                           创建并推送 v<版本> 标签，触发 Release 草稿
#   4) 下载工件到 records/ 与 assets/，按 docs/release.md 完成真机验收与手动晋升
# 完整说明见 docs/release.md；随时运行 `just release-guide` 查看步骤提示。

# 打印当前版本的发布步骤、对应命令与前置条件（只提示，不执行任何操作）
release-guide:
    @Write-Host ""
    @Write-Host "egasp 发布流程（完整说明见 docs/release.md）" -ForegroundColor Cyan
    @Write-Host "版本号取自 src/egasp/version.py，标签格式为 v<版本>（当前为 v0.3.4）。"
    @Write-Host ""
    @Write-Host "[1/6] 提交并推送 main" -ForegroundColor Yellow
    @Write-Host "  git status                 # 工作区必须干净"
    @Write-Host "  git push origin main       # HEAD 必须与 origin/main 一致"
    @Write-Host ""
    @Write-Host "[2/6] 演练构建（只构建不发布）" -ForegroundColor Yellow
    @Write-Host "  just dryrun                # 可加 --check 只校验 token，--no-spreadsheet 跳过安装器"
    @Write-Host ""
    @Write-Host "[3/6] 创建并推送版本标签，生成 GitHub Release 草稿" -ForegroundColor Yellow
    @Write-Host "  git ls-remote origin refs/tags/v<版本>   # 确认远端没有指向其他提交的同名标签"
    @Write-Host "  just upload                # 输入 y 确认；非交互环境用 just --yes upload"
    @Write-Host "  # 该步骤只推送标签并生成草稿，不会直接公开发布或上传 PyPI"
    @Write-Host ""
    @Write-Host "[4/6] 下载候选工件与草稿资产，生成验收模板" -ForegroundColor Yellow
    @Write-Host "  # 将 release-candidate 工件下载到 records/，三个草稿资产下载到 assets/"
    @Write-Host "  `$tag = git describe --tags --exact-match HEAD"
    @Write-Host "  uv run --no-project python tools/release/manifest.py office-template assets --records records --tag `$tag"
    @Write-Host ""
    @Write-Host "[5/6] 真机验收并校验候选" -ForegroundColor Yellow
    @Write-Host "  # 用同一份 EXE 完成 Excel 单装、WPS 单装和双宿主验收，填写 records/office-acceptance.json"
    @Write-Host "  uv run --no-project python tools/release/manifest.py verify assets --records records --tag `$tag"
    @Write-Host ""
    @Write-Host "[6/6] 手动晋升发布" -ForegroundColor Yellow
    @Write-Host "  # 在 GitHub Actions 打开 Release.yml：选择同一标签、关闭 dry_run、填写候选运行 ID 与验收记录"
    @Write-Host "  # 工作流复核后公开草稿并发布到 PyPI；候选工件有保留期，请在过期前完成"
    @Write-Host ""

# 兼容常用说法：just release 等同于 just release-guide
alias release := release-guide

# 发布第 2 步：触发 GitHub Actions 的 Release 工作流做一次 dry_run：只构建、不发布（附加 --check 只校验，--no-watch 立即返回，--no-spreadsheet 跳过安装器）
dryrun *args:
    @uv run --no-project python ./tools/release/ci_dryrun.py {{ args }}

# 检查 .github/workflows 与 .github/actions 引用的 action 版本（附加 --apply 升级可升级的 semver 引用）
actions *args:
    @uv run --no-project python ./tools/release/check_actions.py {{ args }}

# 发布第 3 步：打版本标签并推送，由远端 Release 工作流生成候选草稿（交互确认；非交互环境用 just --yes upload）
[confirm("确认创建并推送版本标签？将触发 Release 工作流生成候选草稿，不会直接公开发布（完整流程见 just release-guide）")]
upload:
    @uv run --locked python ./tools/release/upload.py
