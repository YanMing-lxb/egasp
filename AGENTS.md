# AGENTS.md

## 开始前

1. 先跑基线：`uv run --with ruff ruff check src tools tests` 与 `uv run pytest -q`；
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
src/egasp/            # 运行时包：内核、CLI 旁路、数据、版本与日志配置
  data/               # 乙二醇物性表与图标等数据资源
  locale/             # i18n：templates/*.pot 与 <locale>/LC_MESSAGES/*.po/.mo
tools/
  shared/             # 路径/版本常量、console、性能计时、命令执行等公共件
  build/             # PyInstaller 打包、便携 zip、多尺寸 ICO、VBA 加载项、完整应用 7z
  i18n/              # Babel 四命令封装（pot / add-lang / update / mo）
  release/           # 标签推送与守卫、dry_run 触发、本地 wheel 安装、CI action 版本检查
tests/
  unit/  cli/  integration/  regressions/   # 分层标记由 conftest.py 按目录自动打
```

## 硬约束

- **依赖下限必须钉死**：每条运行时 / dev 依赖都带 `>=` 下限；`[project.optional-dependencies].dev`
  与 `[dependency-groups].dev` 两处逐条一致，由 `tests/unit/test_packaging.py` 护栏校验。
- **不引入 Pydantic**：配置与数据结构沿用标准库 dataclass；不要为了类型校验新增重型序列化依赖。
- **异常与退出码收口**：内核数据缺失 / 超范围 / NaN 时 `raise` 明确异常
  （`PropertyOutOfRangeError` / `InvalidInputError`），不在库内 `sys.exit`；
  退出码只在 `__main__.py` 顶层统一返回。
- **i18n 工具链是 Babel，不是 GNU gettext 外部脚本**：`.pot/.po/.mo` 的抽取、init、
  update、编译均走 `pybabel`（封装在 `tools/i18n/babel.py`，配置 `babel.cfg`，
  依赖 `babel>=2.18.0`）；当前源码尚未接入 `set_language('domain')`，`pot` 等命令
  无 domain 时按设计退出 1。文档表述不要把整套 i18n 笼统称作 gettext 工具链。
- **运行时依赖保持精简**：第三方 `toml` 已由标准库 `tomllib` / `json` 替代，
  不得再加回运行时依赖；未使用的第三方包先确认无引用再移除。
- 注释与日志以中文为主；对外命令行输出保持极简、表格对齐。
- 仓库内不维护手写 winget / scoop 清单：权威清单由 `wingetcreate` 在
  `microsoft/winget-pkgs` 生成（首次本地 `new`，后续 CI `update`）；发布流程与
  排查见 `docs/winget_publish.md`。实际许可证为 `GPL-3.0-or-later`，清单与文档
  不要写成 MIT。

## 常用工具入口

- i18n 语言包：`tools/i18n/babel.py`（`make pot / add-lang / update / mo`）。
- 打包：`make build`（onedir 二进制）、`make icon`（重生成多尺寸 ICO）、
  `make excel-addin`（VBA 加载项）、`make app-builder`（完整应用 7z）、
  `make zip`（winget 便携 zip）、`make whl`（sdist + wheel）。
- 发布辅助：`make dryrun` 触发 Release 工作流 dry_run（只构建不发布）；
  `make actions` 检查 CI action 版本（`ARGS=--apply` 升级 semver 引用）；
  `make upload` 打标签并推送；`make inswhl` 本地安装 wheel。

## 验证

以下命令在 `.venv` 解释器下执行（等价 `uv run …`），不要用系统 Python：

```powershell
uv run --with ruff ruff check src tools tests
uv run python -m compileall -q src/egasp
uv run pytest -q
uv run python -m egasp --version
uv run python -m egasp --format json 25
```

单测单个目录：`uv run pytest -q tests/unit`；按标记选择：`-m unit|cli|integration|regression`。
