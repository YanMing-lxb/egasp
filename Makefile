# ==============================================================================
# egasp Makefile - 项目构建与开发自动化脚本
# ==============================================================================
# 使用方法：make <目标>
# 示例：
#   make build   - 构建源码模式的可执行程序（onedir 目录）
#   make clean   - 清理所有构建产物
#   make whl     - 构建 wheel 和 sdist 分发包
#   make help    - 显示所有可用目标及说明
# ==============================================================================

# 默认目标：显示帮助
.DEFAULT_GOAL := help

# 这些目标是命令而非同名文件/目录；尤其 `build` 与 PyInstaller 的 build/ 目录同名，
# 不声明 .PHONY 时 `make build` 可能被目录时间戳误判为“已是最新”。
.PHONY: help build icon whl inswhl clean pot add-lang update mo excel-addin spreadsheet app-builder zip release-build actions dryrun upload

# 当前 dist 下的 wheel；inswhl 直接交给外层 uv，避免 uv run 嵌套 uv tool 时的锁冲突
WHL = $(wildcard dist/*.whl)

# Windows 下使用 cmd 作为 shell（确保 echo 等内置命令可用）
ifeq ($(OS),Windows_NT)
SHELL := cmd.exe
endif

# ------------------------------------------------------------------------------
# 帮助信息
# ------------------------------------------------------------------------------
help:
	@echo egasp - 可用目标：
	@echo   build        构建源码模式可执行文件（onedir 目录）
	@echo   icon         根据母版重生成多尺寸 Windows ICO
	@echo   whl         构建 Python 分发包（wheel 包 + sdist 源码包）
	@echo   inswhl      安装本地编译生成的 wheel 包
	@echo   clean       清理所有构建产物
	@echo   pot         提取文本字符串至 POT 模板文件（locale/templates/*.pot）
	@echo   add-lang    交互式新增语言代码并初始化全部 .po 文件
	@echo   update      重新提取 POT，合并更新到所有已有语言的 .po 文件
	@echo   mo          将所有语言的 .po 文件编译为二进制 .mo 文件
	@echo   excel-addin 构建旧版 VBA 加载项
	@echo   spreadsheet 构建表格安装包（ARGS 指定载荷目录和 Python 嵌入包）
	@echo   app-builder 汇总二进制、加载项与脚本，打完整应用 7z 包
	@echo   zip         把 onedir 产物打成 winget 便携 zip
	@echo   release-build 构建 Python、CLI 与旧版迁移资产
	@echo   dryrun      触发 GitHub Actions 打包 dry_run（只构建不发布，默认跟踪结果）
	@echo   actions     检查 CI 引用的 action 是否有新版本（ARGS=--apply 可更新）
	@echo   upload      打版本标签并推送至远程仓库
	@echo   help        显示本帮助信息

# ------------------------------------------------------------------------------
# 构建相关目标
# ------------------------------------------------------------------------------

# 构建源码模式可执行程序（onedir 目录模式） - 产物：dist/egasp/
build:
	@uv run python ./tools/build/pack_binary.py pack

# 根据母版图标重生成多尺寸 Windows ICO（手动操作；打包不依赖它）
icon:
	@uv run python ./tools/build/generate_icon.py

# 清理后构建 Python 分发包（wheel + sdist）
whl: clean
	uv build

# 安装本地构建的 wheel 包
# - 用于本地测试安装后的程序行为
# - 不要在 `uv run` 里再调 `uv tool`：父 uv 会持有工具目录锁，
#   Windows 上子 uv 会因 `.lock` 拒绝访问而失败；这里直接在 Makefile 外层执行。
inswhl:
	-@uv tool uninstall egasp
	@uv tool install $(WHL)

# ------------------------------------------------------------------------------
# 清理相关目标
# ------------------------------------------------------------------------------
clean:
	@uv run python ./tools/build/pack_binary.py clean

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

# ------------------------------------------------------------------------------
# Excel/WPS 加载项与完整应用包
# ------------------------------------------------------------------------------

excel-addin:
	@echo "Building legacy VBA add-in..."
	@uv run python ./tools/build/pack_addin.py

spreadsheet:
	@powershell -NoProfile -ExecutionPolicy Bypass -File tools/build/spreadsheet.ps1 $(ARGS)

app-builder:
	@echo "Building full application package..."
	@uv run python ./tools/build/app_builder.py

# 便携 zip：winget 清单的安装源，归档顶层 egasp/，嵌套 egasp/egasp.exe
zip:
	@uv run python ./tools/build/pack_zip.py windows --arch x64

# Python、CLI 与旧版迁移资产
release-build: whl build excel-addin app-builder zip
	@echo "Python, CLI and legacy build complete."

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
