# ==============================================================================
# egasp Makefile - 项目构建与开发自动化脚本
# ==============================================================================
# 使用方法：make <目标>
# 示例：
#   make build   - 构建 Excel/WPS 安装程序
#   make clean   - 清理所有构建产物
#   make whl     - 构建 wheel 和 sdist 分发包
#   make help    - 显示所有可用目标及说明
# ==============================================================================

# 默认目标：显示帮助
.DEFAULT_GOAL := help

# 这些目标是命令，始终执行。
.PHONY: help build icon whl inswhl clean pot add-lang update mo release-build actions dryrun upload

# Windows 下使用 cmd 作为 shell（确保 echo 等内置命令可用）
ifeq ($(OS),Windows_NT)
SHELL := cmd.exe
endif

# ------------------------------------------------------------------------------
# 帮助信息
# ------------------------------------------------------------------------------
help:
	@echo egasp - 可用目标：
	@echo   build        构建 Excel/WPS 安装程序（ARCHIVE 可覆盖默认 Python 嵌入 ZIP）
	@echo   icon         从 SVG 重生成透明 PNG 和多尺寸 Windows ICO
	@echo   whl         构建 Python 分发包（wheel 和 sdist，保留已有构建产物）
	@echo   inswhl      安装当前源码版本的本地 wheel（ARGS=--check 只检查文件）
	@echo   clean       清理 dist 构建产物
	@echo   pot         提取文本字符串至 POT 模板文件（locale/templates/*.pot）
	@echo   add-lang    交互式新增语言代码并初始化全部 .po 文件
	@echo   update      重新提取 POT，合并更新到所有已有语言的 .po 文件
	@echo   mo          将所有语言的 .po 文件编译为二进制 .mo 文件
	@echo   release-build 构建 Windows 安装程序及 Python 分发包
	@echo   dryrun      触发 GitHub Actions 打包 dry_run（只构建不发布，默认跟踪结果）
	@echo   actions     检查 CI 引用的 action 是否有新版本（ARGS=--apply 可更新）
	@echo   upload      打版本标签并推送至远程仓库
	@echo   help        显示本帮助信息

# ------------------------------------------------------------------------------
# 构建相关目标
# ------------------------------------------------------------------------------

# Windows 安装程序输出到 dist/
build:
	@powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "tools/build/spreadsheet.ps1" $(if $(ARCHIVE),-Archive "$(ARCHIVE)") $(ARGS)

# 使用 Inkscape 和 Pillow 重生成 PNG 和 ICO（手动操作；打包使用现成的 ICO）
icon:
	@uv run python ./tools/build/generate_icon.py

# 构建 Python 分发包，保留 dist 中的其他资产
whl:
	uv build --out-dir dist

# 安装本地构建的 wheel 包
inswhl:
	@uv run --no-project python ./tools/release/inswhl.py $(ARGS)

# ------------------------------------------------------------------------------
# 清理相关目标
# ------------------------------------------------------------------------------
clean:
	@uv run python ./tools/build/clean.py

# ------------------------------------------------------------------------------
# 国际化 (i18n) 相关目标 —— 严格遵循 pybabel 官方 4 命令工作流
# 工作流：pot (extract) → add-lang (init) → update (合并新 msgid) → mo (compile)
# ------------------------------------------------------------------------------

pot:
	@uv run python ./tools/i18n/babel.py pot

add-lang:
	@uv run python ./tools/i18n/babel.py add-lang

update:
	@uv run python ./tools/i18n/babel.py update

mo:
	@uv run python ./tools/i18n/babel.py mo

# Windows 安装程序与 Python 分发包
release-build: build whl

# ------------------------------------------------------------------------------
# 发布相关目标
# ------------------------------------------------------------------------------

# 触发 GitHub Actions 的 Release 工作流做一次 dry_run：只构建、不发布
# - 用于在打 tag 前验证打包链路；需要 GH_TOKEN / GITHUB_TOKEN 或 gh auth login
# - 脚本只用标准库，走 --no-project，不受 .venv 平台切换影响
#   make dryrun                 触发并跟踪到结束（失败时命令返回非 0）
#   make dryrun ARGS=--check    只校验 token 与目标，不真的触发
#   make dryrun ARGS=--no-watch 触发后立即返回，只打印运行地址
dryrun:
	@uv run --no-project python ./tools/release/ci_dryrun.py $(ARGS)

# 检查 .github/workflows 与 .github/actions 引用的 action 版本
#   make actions              只读检查；有过期引用时退出码 1
#   make actions ARGS=--apply 把可升级的 semver 引用改写为最新标签（主版本标签不动）
actions:
	@uv run --no-project python ./tools/release/check_actions.py $(ARGS)

# 打版本标签并推送，由远端 Release 工作流生成候选草稿
upload:
	@uv run python ./tools/release/upload.py
