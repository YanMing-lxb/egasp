# AGENTS.md

## 开始前

1. 先跑基线：`uv run --locked ruff check src tools tests`、`uv run --locked ruff format --check src tools tests` 与 `uv run --locked pytest -q`；
   不要凭记忆判断行为或格式是否通过。
2. 确认本次只做哪一类：行为修复 / Python 3.15 迁移 / pathlib 现代化 / 纯风格清理；
   行为修复不要夹带风格轮次，反之亦然。

## 环境事实

- **依赖与环境由 uv 唯一管理**：锁文件 `uv.lock`、环境 `.venv`；
  `uv sync --locked --dev` 装依赖，`uv run …` 跑命令；不要用 pip / conda / poetry
  建环境或往环境里手动装依赖。
- 基线解释器为 **CPython 3.15.2**，`requires-python = ">=3.15"`；`pyproject.toml`
  的 classifiers 与 ruff `target-version = "py315"` 必须与此一致。
- `tools/` 下脚本通过 `sys.path` 引入 `tools/shared`，不依赖运行时安装；版本号由
  `tools/shared/config.py` 从 `src/egasp/version.py` 正则解析。
- 不修改系统环境变量，不联网安装，不打 tag、不 push、不发布 PyPI / GitHub Release，
  除非用户明确要求。

## 目录布局

```
src/egasp/            # 运行时包：Mixture/State API、内核、契约、CLI、数据、版本与日志配置
  data/                 # 内嵌系数模型 _egw_tp5.py / _egw_sr1.py 与图标
addin/                # 表格加载项的 VBA 模块与功能区 XML
tools/
  shared/             # 路径/版本常量、console、性能计时、命令执行等公共件
  build/             # 多尺寸 ICO、Excel/WPS 加载项与安装器
  release/           # 标签推送与守卫、dry_run 触发、本地 wheel 安装、CI action 版本检查
tests/
  unit/  cli/  integration/  regressions/   # 分层标记由 conftest.py 按目录自动打
```

## 硬约束

- **依赖下限必须钉死**：每条运行时 / dev 依赖都带 `>=` 下限；开发与构建期依赖统一写在
  `[dependency-groups].dev`（PEP 735），不再重复维护 `[project.optional-dependencies].dev`，
  由 `tests/unit/test_packaging.py` 护栏校验。
- **不引入 Pydantic**：配置与数据结构沿用标准库 dataclass；不要为了类型校验新增重型序列化依赖。
- **异常与退出码收口**：内核数据缺失 / 超范围 / NaN 时 `raise` 明确异常
  （`PropertyOutOfRangeError` / `InvalidInputError`），不在库内 `sys.exit`；
  退出码只在 `__main__.py` 顶层统一返回。
- **当前版本不包含翻译链**：`src/egasp` 没有 `set_language('domain')` 调用，`tools/i18n`、`babel.cfg`、`src/egasp/locale` 与 Babel 开发依赖已移除；不要再恢复半成品 i18n 目标。需要国际化时按 gettext/Babel 正式接入并补 smoke test。
- **运行时依赖保持精简**：第三方 `toml` 已由标准库 `tomllib` / `json` 替代，
  不得再加回运行时依赖；未使用的第三方包先确认无引用再移除。
- 注释与日志以中文为主；对外命令行输出保持极简、表格对齐。
- 实际许可证为 `GPL-3.0-or-later`。发布流程见 `docs/release.md`。

## 常用工具入口

- 打包：`just build`（Excel/WPS 安装程序，可追加 `-Offline` / `-Archive <zip>`）、`just icon`（重生成多尺寸 ICO）、
  `just whl`（sdist + wheel）、`just release-build`（安装程序与 Python 分发包）。
- 本地校验：`just lint`（ruff check + ruff format --check + just --fmt --check）、`just test`（pytest -W default）、
  `just check`（lint + test + compileall + CLI 冒烟）、`just fmt`（ruff format + just --fmt）。
- 发布辅助：`just dryrun` 触发 Release 工作流 dry_run（只构建不发布，可追加 `--check` / `--no-spreadsheet`）；
  `just actions` 检查 CI action 版本（附加 `--apply` 升级 semver 引用）；
  `just upload` 先打印中文发布引导并交互确认（y/yes 确认，n 或直接回车取消；非交互环境可直接运行 `uv run --locked python tools/release/upload.py`），确认后打标签并推送；
  `just download` 自动下载候选工件/草稿资产并生成验收模板；`just promote` 校验验收记录并触发 Release.yml 晋升发布；
  `just inswhl` 安装当前版本的本地 wheel，附加 `--check` 只检查。
- 发布说明：`uv run python tools/release/changelog_notes.py v0.3.5` 提取
  `CHANGELOG.md` 对应章节；`just upload` 仍是打标签入口。

## 验证

本地完整校验可直接运行 `just check`（等价于下方命令与 `just --fmt --check`）。以下命令在 `.venv` 解释器下执行（等价 `uv run …`），不要用系统 Python：

```powershell
uv run --locked ruff check src tools tests
uv run --locked ruff format --check src tools tests
uv run python -m compileall -q src/egasp
uv run pytest -q
uv run python -m egasp --version
uv run python -m egasp --format json 25
```

单测单个目录：`uv run pytest -q tests/unit`；按标记选择：`-m unit|cli|integration|regression`。

`justfile` 已固定 `UV_DEFAULT_INDEX=https://pypi.org/simple`。若在手工终端遇到 `uv run --locked`
误报锁文件需更新（通常是继承的镜像变量导致），追加 `--default-index https://pypi.org/simple` 即可。
