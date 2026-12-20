# ==============================================================================
# egasp justfile - 项目构建与开发自动化脚本
# ==============================================================================
# 使用方法：just <目标>
# 示例：
#   just build        构建 Excel/WPS 安装程序（可追加 -Offline / -Archive <zip> 等脚本参数）
#   just clean        清理构建产物、发布暂存 records/assets 与各类缓存
#   just whl          构建 wheel 和 sdist 分发包
#   just              显示所有可用目标及说明
# ==============================================================================

# 固定官方 PyPI 索引：避免本机镜像环境变量导致 uv 锁文件误判
export UV_DEFAULT_INDEX := "https://pypi.org/simple"

# Windows 下统一用 PowerShell 执行 recipe
set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-Command"]

# 发布流程引导（dryrun / upload / download / promote 共用，保证步骤与命令一致）
release_guide := '''
egasp 发布流程（共 6 步，完整说明见 docs/release.md；中途放弃发布用 just rollback）：
  1) git push origin main    提交并推送 main（工作区干净，HEAD 与 origin/main 一致）
  2) just dryrun             远端演练构建与无 Office 验收（只构建不发布）
  3) just upload             创建并推送 v<版本> 标签，并等待 Release 工作流生成候选草稿
  4) just download           自动等待标签构建并下载候选工件与草稿资产，校验哈希并生成验收模板
  5) 手动真机验收            用同一份 EXE 完成 Excel/WPS 单装与双宿主验收，填写 records/office-acceptance.json
  6) just promote            校验验收记录并触发 Release.yml 晋升发布（自动跟踪运行结果）
  放弃发布：just rollback    撤销本地/远端 v<版本> 标签并删除未公开的草稿 Release
'''

# 发布/晋升的交互确认提示（upload / promote 共用）
confirm_prompt := '是否继续？输入 y 回车确认，输入 n 或直接回车取消 (y/N)'

# 显示所有可用目标及说明（默认目标）
default:
    @just --list

# 兼容 make 习惯：just help 等同于 just
alias help := default

# 打印发布引导标题与 6 步流程（私有辅助目标，不作为公开命令展示）
[private]
_release_banner step title:
    @Write-Host ""
    @Write-Host "egasp 发布引导（当前：第 {{ step }} 步 / 共 6 步 —— {{ title }}）" -ForegroundColor Cyan
    @Write-Host "{{ release_guide }}"

# ------------------------------------------------------------------------------
# 构建相关目标
# ------------------------------------------------------------------------------

# 构建 Excel/WPS 安装程序（透传脚本参数，如：just build -Offline；-Archive <zip> 覆盖默认嵌入包）
[group('构建')]
build *args:
    @powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "tools/build/spreadsheet.ps1" {{ args }}

# 使用 Inkscape 和 Pillow 重生成透明 PNG 和多尺寸 Windows ICO（手动操作；打包使用现成的 ICO）
[group('构建')]
icon:
    @uv run --locked python ./tools/build/generate_icon.py

# 构建 Python 分发包（wheel 和 sdist，保留 dist 中已有构建产物）
[group('构建')]
whl:
    uv build --out-dir dist

# 安装当前源码版本的本地 wheel（附加 --check 只检查文件，如：just inswhl --check）
[group('开发')]
inswhl *args:
    @uv run --no-project python ./tools/release/inswhl.py {{ args }}

# 生成并打开查询面板离线交互预览（附加 --no-open 只生成不打开，如：just preview --no-open）
[group('开发')]
preview *args:
    @uv run --no-sync python ./tools/build/preview_query_panel.py {{ args }}

# 只检查代码与 justfile 格式（ruff check + ruff format --check + just --fmt --check）
[group('开发')]
lint:
    @uv run --locked ruff check src tools tests
    @uv run --locked ruff format --check src tools tests
    @just --fmt --check

# 自动格式化 Python 代码与 justfile（ruff format + just --fmt）
[group('开发')]
fmt:
    @uv run --locked ruff format src tools tests
    @just --fmt

# 运行全量测试（与 CI 一致，包含 DeprecationWarning）
[group('开发')]
test:
    @uv run --locked pytest -q -W default

# 本地完整校验：lint + test + 编译检查 + CLI 冒烟（与 AGENTS.md / CI 一致）
[group('开发')]
check: lint test
    @uv run --locked python -m compileall -q src/egasp
    @uv run --locked python -m egasp --version
    @uv run --locked python -c "import json, subprocess, sys; data = subprocess.check_output([sys.executable, '-m', 'egasp', '--format', 'json', '25']); json.loads(data.decode('utf-8-sig'))"

# ------------------------------------------------------------------------------
# 清理与组合目标
# ------------------------------------------------------------------------------

# 清理 dist/build、发布暂存 records/assets、egg-info 与 pytest/ruff/__pycache__ 缓存
[group('开发')]
clean:
    @uv run --locked python ./tools/build/clean.py

# 构建 Windows 安装程序及 Python 分发包
[group('构建')]
release-build: build whl

# ------------------------------------------------------------------------------
# 发布相关目标
# ------------------------------------------------------------------------------
# 发布顺序（完整说明见 docs/release.md；运行 just dryrun / upload / download / promote 时会自动打印引导）：
#   1) git push origin main                  本地 HEAD 必须与 origin/main 一致
#   2) just dryrun                           远端演练构建与无 Office 验收（不发布）
#   3) just upload                           打印引导并确认后创建并推送 v<版本> 标签，触发 Release 草稿
#   4) just download                         自动下载候选工件/草稿资产，校验并生成真机验收模板
#   5) 手动真机验收                          填写 records/office-acceptance.json
#   6) just promote                          校验验收记录并触发 Release.yml 晋升发布

# 发布第 2 步：打印发布引导并触发 GitHub Actions 的 Release 工作流做一次 dry_run：只构建、不发布（附加 --check 只校验，--no-watch 立即返回，--no-spreadsheet 跳过安装器）
[group('发布')]
[no-exit-message]
dryrun *args: (_release_banner "2" "演练构建 dryrun")
    @Write-Host "本命令只触发远端只构建不发布的演练，不会创建标签、草稿或公开发布。"
    @Write-Host "前置条件：工作区干净、HEAD 与 origin/main 一致、GH_TOKEN 或已登录 gh（需 actions:write）。"
    @Write-Host ""
    @uv run --no-project python ./tools/release/ci_dryrun.py {{ args }}

# 检查 .github/workflows 与 .github/actions 引用的 action 版本（附加 --apply 升级可升级的 semver 引用）
[group('开发')]
actions *args:
    @uv run --no-project python ./tools/release/check_actions.py {{ args }}

# 发布第 3 步：先显示中文发布引导并交互确认（y/yes 确认，n 或回车取消），确认后打版本标签并推送，并自动等待标签构建结果（附加 --no-wait 立即返回，--interval <秒> 调整轮询间隔）
[group('发布')]
[no-exit-message]
upload *args: (_release_banner "3" "创建并推送版本标签")
    @Write-Host "本步骤会创建并推送 v<版本> 标签（版本取自 src/egasp/version.py），并自动等待 Release 工作流生成候选草稿。"
    @Write-Host "不会直接公开发布或上传 PyPI；前置条件：工作区干净、在 main、HEAD 与 origin/main 一致、远端无冲突标签。"
    @Write-Host ""
    @$ans = ''; try { $ans = (Read-Host '{{ confirm_prompt }}').Trim().ToLower() } catch { $ans = '' }; if ($ans -in @('y','yes')) { uv run --locked python ./tools/release/upload.py {{ args }}; exit $LASTEXITCODE } else { Write-Host '已取消：未创建标签、未推送。' -ForegroundColor DarkGray; exit 0 }

# 发布第 4 步：自动等待标签构建并下载候选工件到 records/、草稿资产到 assets/，校验哈希并生成 Office 验收模板（附加 --run-id 指定运行，--no-wait 不等待）
[group('发布')]
[no-exit-message]
download *args: (_release_banner "4" "下载工件并生成验收模板")
    @Write-Host "自动定位标签对应的 Release 构建（进行中会自动等待直到出结果），下载 release-candidate 与草稿资产，校验 SHA-256 并生成 records/office-acceptance.json。"
    @Write-Host "前置条件：已检出标签提交、工作区干净、gh 已登录；records/ 与 assets/ 需为空（避免覆盖已填写的验收记录）。"
    @Write-Host ""
    @uv run --no-project python ./tools/release/fetch_release.py {{ args }}

# 发布第 6 步：先显示中文发布引导并交互确认（y/yes 确认，n 或回车取消），校验本地候选/验收记录后触发 Release.yml 晋升发布
[group('发布')]
[no-exit-message]
promote *args: (_release_banner "6" "校验并触发晋升发布")
    @Write-Host "本步骤会复核本地候选资产与 records/office-acceptance.json，然后触发远端 Release.yml："
    @Write-Host "复核候选运行后公开 GitHub Release 草稿并发布到 PyPI。"
    @Write-Host "前置条件：已完成第 4 步 just download，并用同一份 EXE 完成 Excel/WPS 真机验收且所有 checks 已填写为通过。"
    @Write-Host ""
    @$ans = ''; try { $ans = (Read-Host '{{ confirm_prompt }}').Trim().ToLower() } catch { $ans = '' }; if ($ans -in @('y','yes')) { uv run --no-project python ./tools/release/promote.py {{ args }}; exit $LASTEXITCODE } else { Write-Host '已取消：未触发晋升发布。' -ForegroundColor DarkGray; exit 0 }

# 发布兜底：撤销当前版本尚未公开的发布内容（本地标签、远端标签与 GitHub 草稿 Release；附加 --check 只检查，--yes 跳过确认）
[group('发布')]
[no-exit-message]
rollback *args:
    @Write-Host ""
    @Write-Host "egasp 发布清理（仅撤销未公开内容）" -ForegroundColor Cyan
    @Write-Host "会先列出将删除的本地标签、远端标签与 GitHub 草稿 Release 并二次确认；已公开的 Release 会拒绝删除。"
    @Write-Host "不会改动 main 分支提交、Actions 运行记录以及本地 records/、assets/。"
    @Write-Host ""
    @uv run --no-project python ./tools/release/rollback.py {{ args }}
