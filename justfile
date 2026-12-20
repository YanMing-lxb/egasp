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

# 触发 GitHub Actions 的 Release 工作流做一次 dry_run：只构建、不发布（附加 --check 只校验，--no-watch 立即返回，--no-spreadsheet 跳过安装器）
dryrun *args:
    @uv run --no-project python ./tools/release/ci_dryrun.py {{ args }}

# 检查 .github/workflows 与 .github/actions 引用的 action 版本（附加 --apply 升级可升级的 semver 引用）
actions *args:
    @uv run --no-project python ./tools/release/check_actions.py {{ args }}

# 打版本标签并推送，由远端 Release 工作流生成候选草稿（交互确认；非交互环境用 just --yes upload）
[confirm("确认打版本标签并推送到远端仓库？")]
upload:
    @uv run --locked python ./tools/release/upload.py
