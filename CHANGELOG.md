<!--
 *  =======================================================================
 *  ·······································································
 *  ·······································································
 *  ····Y88b···d88P················888b·····d888·d8b·······················
 *  ·····Y88b·d88P·················8888b···d8888·Y8P·······················
 *  ······Y88o88P··················88888b·d88888···························
 *  ·······Y888P··8888b···88888b···888Y88888P888·888·88888b·····d88b·······
 *  ········888······"88b·888·"88b·888·Y888P·888·888·888·"88b·d88P"88b·····
 *  ········888···d888888·888··888·888··Y8P··888·888·888··888·888··888·····
 *  ········888··888··888·888··888·888···"···888·888·888··888·Y88b·888·····
 *  ········888··"Y888888·888··888·888·······888·888·888··888··"Y88888·····
 *  ·······························································888·····
 *  ··························································Y8b·d88P·····
 *  ···························································"Y88P"······
 *  ·······································································
 *  =======================================================================
 * 
 *  -----------------------------------------------------------------------
 * Author       : 焱铭
 * Date         : 2025-04-24 12:30:56 +0800
 * LastEditTime : 2026-09-22 15:57:33 +0800
 * Github       : https://github.com/YanMing-lxb/
 * FilePath     : /egasp/CHANGELOG.md
 * Description  : 
 *  -----------------------------------------------------------------------
 -->

# CHANGELOG

<!-- ### 新增功能
- 添加了对新文件格式的支持。
- 增加了自动保存功能，防止数据丢失。

### 改进
- 优化了代码结构，提升了运行效率。
- 改进了用户界面，使其更加直观易用。

### 修复
- 修复了在特定情况下程序崩溃的问题。
- 修正了若干已知的bug。

### 其他
- 新增 CHANGELOG.md 文件，用于记录版本更新日志。
 -->

## v0.3.5（2026-12-21）

> 面向“最优雅 API + 高效率 + 高精度”的公共契约重构：统一 `Mixture` / `State` / `Property` / `PhaseStatus`，六物性规范顺序改为 `rho, cp, k, mu, h, s`，消除物理相界与有效域语义混淆；同步 CLI JSON、文档、测试、表格桥接与 phex，不保留旧入口或兼容层；版本号仍为 `0.3.5`。

### 破坏性变更
- 公开面收敛为 `Mixture`、`State`、`Property`、`PhaseStatus` 与固定布局常量；删除顶层短常量 `RHO/CP/K/MU/H/S`，删除 `EGASP`、`compile_mixture`、`CompiledMixture`、`TP5Runtime`/`SR1Runtime`、`kernel` 模块、`get_kernel`/`clear_kernel_cache` 等旧入口与兼容层。
- 六物性固定顺序统一为 `rho, cp, k, mu, h, s`：`Property` 枚举声明顺序、`PROPERTY_NAMES`、`PROPERTY_INDEX`、`PROPERTY_UNITS`、`State` 字段、`properties()` 行序、CLI JSON 字段与表格桥接展示顺序全部一致。
- 公共命名一次切换到完整名称：`Mixture(..., temperature_unit=...)`、`property()`、`properties()`、`phase_status()`、`in_valid_range()`、`model_temperature_range`、`freezing_point`、`boiling_point`、`valid_range`；`State` 字段改为 `temperature_unit, temperature, mass_fraction, volume_fraction, valid_min, valid_max, phase_status, rho, cp, k, mu, h, s`，提供 `values` / `derived()` / `to_dict()`。
- 有效域与物理相界严格分离：`model_temperature_range` 表示模型数据域，`freezing_point` / `boiling_point` 表示物理相界，`valid_range` 表示当前浓度下六物性可用单相温区；`phase_status()` 返回 `PhaseStatus` 枚举 `single_phase` / `phase_invalid` / `outside_domain`，`in_valid_range()` 与有效域严格一致。
- 旧坐标查询入口删除：统一使用 `state(T=/h=/s=)` 与 `temperature(h=/s=)`，无兼容 wrapper；超有效域统一抛 `PropertyOutOfRangeError`，输入错误统一抛 `InvalidInputError`。
- 表格桥接 ABI 重新规划为 `1.1`（跨语言整数握手码 `101`，按 `major * 100 + minor` 计算），物性编号连续化为 1–10（`rho/cp/k/mu/h/s/tf/tb/vf/mf`）；编号、状态码、基准/温度单位编码、物性代码与别名、展示单位/精度/换算、内置物性组与单位制统一由 `egasp._abi_contract` 单一来源生成 VBA 契约模块与 C 探针头文件，查询面板与 CLI 同步从该来源派生，删除散落的手写映射，不保留旧编号兼容。

### 内核与 API
- 内部模块拆分并重命名：`_properties.py`（`Property` / `PhaseStatus` / 行序与单位唯一来源）、`_state.py`（`State`）、`_datasets.py`（`Dataset` / `get_dataset` / `clear_dataset_cache`）、`_inversion.py`（反解缓存与算法）、`_model.py`（解码与标量/数组求值内核）；删除 `_contract.py`、`results.py`、`kernel.py`。
- `properties(T, names=...)` 返回 `(len(names), *T.shape)` C 连续数组；`property(name, T)` 标量走纯 Python 快路径、数组返回同形状 ndarray；标量状态与标量属性查询不加载 numpy，`import egasp` 保持轻量。
- 固定浓度求值把浓度维吸收到一维温度权重并按 `names` 缓存；数组路径分组堆叠权重矩阵，小数组使用余弦展开 Chebyshev 基，大数组使用原地递推。
- T(h)/T(s) 反解仅在 egasp 内部加速：以现有 h(T)/s(T)/cp 曲面为唯一权威，惰性构建 49 个单调三次 Hermite 锚点，区间定位 + safeguarded Newton 精修；标量纯 Python、数组按需 numpy，单点数组复用标量核心；不修改 lab 数据包 `_egw_tp5.py` / `_egw_sr1.py`。
- CLI JSON 保持 `schema_version=2` 不变；记录字段顺序为 `temperature, phase_status, mass, volume, valid_min, valid_max, freezing_point, boiling_point, rho, cp, k, mu, h, s`，`units` 同步覆盖有效域与物理相界温度字段；表格显示物理冰点/沸点与有效域边界。
- 新增可重复基准与精度验收脚本 `tools/benchmark_api.py`（支持 `--old-src` 对照旧实现）以及全网格精度、反解精度与 Newton 残差回归测试。

### 性能与精度
- 固定环境（Windows、Python 3.15.2、numpy 2.5.5）实测：`Mixture` 构造约 4.8 µs；标量 5 物性约 3.8 µs；数组 5 物性 n=24 约 23.5 µs、n=496 约 36.6 µs；标量 `temperature(h)` 热启动约 3.5 µs；数组反解 n=24 约 35.8 µs；1 点数组反解约 4.6 µs（约为标量路径 1.30 倍）。
- 精度验收：六物性全网格标量/数组与旧实现对照最大值域相对差 ≤1e-12；反解与旧实现最大温度误差 ≤1e-9 K（实测约 1.5e-13 K）；Newton 温度等效残差 ≤1e-11 K；全网格与有效域/异常语义回归通过。
- 内嵌数据包与 egasp-property-lab 通过纯数据打包器生成，加载时校验版本、单位、参考态、浓度换算与六物性顺序契约；本版本仅重构 egasp 计算与公共契约，不重拟合、不修改 lab 数据包。

## v0.3.4（2026-12-20）

> 端点修复、内嵌连续系数模型、熵值支持、标量快路径、热力学一致性与精度包线；TP5 0.1.16、SR1 0.1.5。

### 新增功能

- 全链路支持比熵 `s`：Python、编译表、`EGASP.prop()/props()`、CLI 表格与 JSON、表格桥接 ABI 3（属性编号 10）、Excel/WPS 公式别名 `s`/`entropy` 与查询面板物性卡片。
- 新增单物性/全量标量快路径与结果对象：`EGASP.prop()/props()/state()/phase()/derived()`、`TP5Runtime/SR1Runtime` 的 `prop_scalar()/props_scalar()/phase_and_props_scalar()` 与编译切片标量入口；标量查询只依赖标准库。
- 新增 `egasp[array]` 可选依赖：仅数组/批量接口需要 numpy；`import egasp` 保持轻量，不预加载 numpy、rich 或内嵌模型。
- 新增查询面板离线预览 `just preview`（生成单个自包含 HTML，无需 Excel/WPS）。
- 新增精度包线文档 `docs/accuracy.md`。
- 新增 CLI 子命令 `egasp starccm`（别名 `egasp ccm`）`[VOLUME_FRACTION] [-o CSV]`：按体积分数（省略默认 `0.5`）导出 STAR-CCM+ `Table(T)` 物性表（列 `T_K,rho,cp,k,mu`，覆盖 `valid_range` 的均匀 0.25 K 笛卡尔网格，支持 Cubic Interpolation），默认输出文件名 `egw<体积百分比>.csv`（如 `egw50.csv`），成功后默认打印「STAR-CCM+ 设置」教程，并补充文档 `docs/starccm.md`、单元/CLI/子进程/精度回归测试。
- 统一美化 CLI 终端输出（参照 PyTeXMK 风格）：固定 74 列版心与 ANSI 配色、中文分组帮助（`用法:` 与「输入参数 / 输出选项 / 其他」）、单温度双栏表去掉 `fraction` 字样、多温度 7 列表格完整展示、错误/中断/日志续行对齐，并补充排版回归测试。

### 改进与性能

- 物性适配层全面切换至内嵌连续系数模型：`TP5Runtime/SR1Runtime` 直接解码 `src/egasp/data/_egw_tp5.py`、`_egw_sr1.py`，不再读取离散表或派生 sidecar；移除质量分级、离散表访问与 `EGASP_*_PACKAGE` 环境变量依赖。
- 标量求值重构（生成模板与数据同步更新）：按物性预编译系数行，六个物性共享 Chebyshev/幂基函数，相界与覆盖插值改用 `bisect` + 缓存锚点，内积使用 `math.sumprod` 补偿求和；`TP5Runtime.props_scalar` 与 `phase_and_props_scalar` 合并重复校验与换算。实测单点 `prop()` 约 6.5–7 µs、`props()`/`state()` 约 18–21 µs（原 34–41 µs）、`fb_props()` 约 3.2 µs；批量 numpy 路径保持按基函数分组复用、线程本地缓冲与原地运算（100k 点六物性约 0.25 µs/点）。补偿求和使部分结果在末位 1 ulp 上更精确，公开金值与测试同步更新。
- 重构 TP5 焓熵曲面生成：h/s 由拟合后的 cp 积分构造（H=h0+∫cp dT，S=s0+∫cp/T dT），11,182 个内部网格点上 dH/dT 与 cp、dS/dT 与 cp/T 最大相对偏差 0.0041% / 0.0037%。
- TP5 重新评估 k/cp 张量阶数（cp 5×4、k 2×2）；相界曲面由 21 节点加密为 114 节点 PCHIP；SR1 按同口径重新拟合。
- 简化数据包结构：物性参数库只保留 `src/egasp/data/_egw_tp5.py` 与 `_egw_sr1.py`，移除 `egw-tp5` 与 `egw-sr1` 归档目录、旧包装模块及 manifest/schema 副本；`TP5Runtime/SR1Runtime` 合并进 `egasp.data.runtime_adapter`，内嵌模型首次访问时才导入。
- 查询面板与加载项：统一主题色/字体/布局与扁平按钮底板，修复 WPS 加载窗体即显示导致模态 `Show` 报错，`Workbook_Open` 注册公式参数提示；查询面板扩展为 10 项物性（含熵值），按「单物性 → 热物性 → 相变与浓度 → 全部」排序；优化常驻窗体、控件引用缓存、延迟预览与注册表合并存储；修复 `°F` 单位公式/预览/重置/单元格引用与 `EGASP_BuildFormula` 行为分叉。
- 精简 Excel/WPS 私有运行时与依赖载荷：跳过未用依赖与 NumPy 自测，排除未用标准库扩展并重写 `python315.zip`；构建自检补充表格输出验证。
- CLI 与 API 契约收口：模块级 `phase()/derived()` 导出；CLI JSON 全精度数值 + `schema_version=2`，相态无效/表外显式 `null`；表格输出两行紧凑表头、NaN/Inf 统一 `N/A`；核心实例按数据集惰性构造；`normalize_query_type()`/`validate_prop_key()` 接受空白与大小写变体。
- 精度验收新增包线门禁与相对基线回退阻断：混合物 rho MAPE 0.30%、cp MAPE 2.96%，纯水 cp 对 IF97 MAPE 0.34%；μ 独立实验室不足 3 个，门禁如实记为未过。

### 修复

- 相界单一口径：生成仓求值器与内嵌模板导出 `phase_limits(w)`，TP5 按 `mass_pct`、SR1 按 `vol_pct` 线性插值，`phase_status`、标量求值与批量掩码共用；修复相界双口径导致的 `state().phase == phase_invalid` 但六物性仍有限。
- 输入与异常收口：所有浓度入口统一 0–1 小数分数；NaN/Inf/非标量/布尔/字符串/复数与超大整数统一抛 `InvalidInputError`（未知物性或非字符串物性名同样收口）；`normalize_temp_unit(None)` 不再泄漏 `AttributeError`；`CompiledMixture.evaluate()` 超温抛 `PropertyOutOfRangeError`，不再静默钳制。
- `RuntimeAdapter.mass_fraction()/volume_fraction()/phase_limits()/phase()/at()/at_many()` 对 NaN/Inf/非法输入统一 `InvalidInputError`，有限越界 `PropertyOutOfRangeError`；`phase_and_props_scalar` 保持与 `fb_props`/`props` 一致口径。
- CLI `-u K` 越界按输入单位报错；交互模式拒绝 `nan`/`inf`；JSON 输出失败仅写 stderr；表格桥接在冰点/沸点缺测时返回 `OUT_OF_RANGE`。
- 修复 `evaluate()`/`evaluate_checked()` 对派生量 `nu/alpha/pr` 的支持，strict 与非 strict 相界容差统一 ±1e-9；修复 `evaluate_many()/evaluate_all_many()` 的向量化派生路径并补齐 `_derive_numeric`。
- VBA 加载项移除全部测试钩子（86 个过程），构建自检拒绝测试符号；`SplitArguments` 跟踪嵌套括号层级；`InsertBatch` 增加目标区越界预检；`EGASP_Native.bas`、`customUI.xml`、`*.ps1` 与 `ChineseSimplified.isl` 统一 LF，`.xlam` 双构建 SHA-256 一致。
- 查询面板与帮助页修正 `°F`、单位换算、熵值属性、别名、覆盖率、参考态与越界说明；`EGASP_QueryHelpers.bas` 移除未接线空壳函数。

### 构建与发布

- 用 `justfile` 替换根目录 `Makefile`：目标保持 `build / icon / whl / inswhl / clean / release-build / dryrun / actions / upload / preview`，`just` 默认列出全部目标、支持参数透传；新增 `lint` / `test` / `check` / `fmt` 本地校验入口；`just --list` 按构建/开发/发布分组，发布引导由私有参数化依赖统一输出，`upload` / `promote` 使用交互确认（y/yes 确认，n 或回车取消并退出 0）。
- `justfile` 顶部固定 `UV_DEFAULT_INDEX=https://pypi.org/simple`，避免本机镜像环境变量导致 `uv run --locked` 误判锁文件；构建脚本与 `.github/workflows` 使用同一官方索引与 `.python-version`（3.15.2）。
- 依赖收口：`[dependency-groups].dev` 统一承载构建期依赖（补 `cffi`/`pywin32`），移除无引用的 `jsonschema` 及其锁文件传递依赖；运行时依赖仅 `rich`、`rich_argparse`，可选 `array=[numpy]`。
- 移除 `spreadsheet_bridge.py.lock` 与 `spreadsheet_host_probe.py.lock`，桥接 DLL、`EGASP.xlam` 与安装器共用同一临时锁定环境；安装器显式引用仓库内 `tools/build/ChineseSimplified.isl`；安装器在 `Excel.Application` 被 WPS 接管时从 App Paths 定位真实 Excel。
- 发布链：`tools/release/changelog_notes.py` 提取章节作为 GitHub Release 正文；`just dryrun` 要求工作区干净且 HEAD 与远端分支一致；`just upload` 打印中文引导并确认后打标签，`just download` 自动下载候选工件/草稿资产并校验哈希，`just promote` 校验候选资产并触发 `Release.yml` 晋升；Release 草稿/晋升校验候选运行与候选资产；CI 运行 ruff、全量 pytest、compileall、CLI 冒烟与 Windows `.xlam`/载荷契约校验；`check_actions` 扫描 6 个引用并保持 0 过期。
- 版本、`uv.lock` 与 `CHANGELOG.md` 同步为 `0.3.4` / `v0.3.4`；同步更新 README、AGENTS、构建/发布文档与脚本提示语中的 `just` 入口。

### 数据与数据包

- 物性数据包 EGW-TP5 升级至 0.1.16、EGW-SR1 升级至 0.1.5，内嵌模块与版本标签同步；内嵌模型元数据、相界面锚点形状/单调性、端点密度与 25 °C 参考温度在构造期校验。
- TP5 h/s 统一以 25 °C 为显热积分起点叠加随浓度变化的非零绝对基准 h0/s0（不是置零）；同浓度取差值才有物理增量意义。派生量 `nu/alpha/Pr` 不随包分发，按定义现算。
- 浓度精确节点保留 `1e-3 vol%` 吸附，避免端点被相邻空行乘成 NaN；批量与标量相界容差、锚点吸附口径一致。

### 已知边界

- `dataset="sr1"` 仅在 Python 库 API 提供；SR1 六物性覆盖 10–90 vol%、-35–125 °C，相界与浓度换算覆盖 0–100 vol%，覆盖外返回 `NaN`。
- TP5 覆盖 0–100 vol%、-50–125 °C；纯水近沸点（90–99 °C）μ 偏高（相对 CoolProp MAPE 14.0%、max 21.7%），50–90 vol% 低温区 cp 偏差最大，均已在 `docs/accuracy.md` 记录。
- 数组/批量接口与 `CompiledMixture.evaluate()` 需要安装 `egasp[array]`；标量库、CLI 与表格桥接不需要 numpy。

## v0.3.3

> 🔧 工程化收尾：Python 3.15 基线、工具链子包化、Babel i18n、双工作流 CI/CD、winget 发布链路与 PyInstaller 打包瘦身

### 🔧 工程化与工具链

- **Python 基线升级到 CPython 3.15.2**：`requires-python = ">=3.15"`，classifiers 仅保留 3.15，Ruff `target-version = "py315"`；移除第三方 `toml`，运行时依赖保持精简
- **依赖下限钉死并双写一致**：`[project.optional-dependencies].dev`（PEP 621）与 `[dependency-groups].dev`（PEP 735）逐条对齐；新增打包护栏测试 `tests/unit/test_packaging.py`，守护 Python 基线、依赖下限、PEP 639 许可证表达式与 Ruff/pytest 目标
- **tools 全面子包化**：拆为 `shared / build / i18n / release` 四个子包；旧扁平脚本 `config.py / utils.py / lang_tool.py / make.py / pack.py / app_builder.py / build_addin.py / test_addin.py` 移除
- **tests 分层**：`unit / cli / integration / regressions` 目录，`conftest.py` 按目录自动打分层标记，并提供 `repo_root` fixture 与真实 CLI 子进程启动器
- **i18n 迁移到 Babel**：`tools/i18n/babel.py` 封装 `pybabel` 四命令（pot / add-lang / update / mo），根目录补 `babel.cfg` 与 `locale/templates/` 骨架；旧 GNU gettext 外部脚本链弃用
- **CI/CD 双工作流**：`CI.yml` 在 Ubuntu + Windows 矩阵跑 Ruff 与 pytest；`Release.yml` 支持 tag 触发与手动 dry-run，含 build-package / build-windows / OIDC 发 PyPI / GitHub Release 四个 job；旧 `Publish.yml` 退役
- **winget 发布链路**：`Release.yml` 新增 `release-gate` 前置预检（token 存在性、仓库访问、winget-pkgs fork 与上游对齐）与 `publish-to-winget` job（内联官方 wingetcreate `update` 提交 PR）；便携 zip 由 `tools/build/pack_zip.py` 产出 `egasp-<ver>-windows-x64.zip`；流程与排查见 `docs/winget_publish.md`
- **工具链补强**：`tools/build/generate_icon.py` 从母版重生成多尺寸 Windows ICO（Pillow 列为 dev 依赖，两处一致）；`tools/release/ci_dryrun.py` 打 tag 前触发远端 dry_run；`upload.py` 标签守卫拒绝覆盖已存在且不指向当前 HEAD 的标签；`run_command` 支持环境变量注入、超时终止进程树与失败输出回填；PyInstaller 打包 `--exclude-module PIL`，源码不引用 Pillow，避免把图标工具依赖收进二进制 `_internal`
- **移除内置启动更新检查**：CLI 不再后台请求 GitHub Release 比对版本，删除 `src/egasp/check_version.py` 与 `--no-update-check` 参数；`platformdirs` 随之从依赖移除，`packaging` 降为 dev 依赖（仅供打包护栏测试）
- **PyInstaller 打包瘦身**：分组排除源码未使用的 numpy 子模块（f2py/tests/testing/ma/polynomial/fft/random/doc）、开发期包（setuptools/babel/pytest/pywin32 等）与 rich 可选惰性依赖（pygments/markdown-it/mdurl）；剔除未使用的标准库扩展（ssl/hashlib/multiprocessing/pyexpat/bz2/lzma/socket/select/decimal/zstd）及源码陈旧字节码；便携 zip 由 24.71 MB 降至 16.70 MB，exe 由 7.80 MB 降至 3.99 MB；排查方法、排除清单与回退记录沉淀至 `docs/packaging_slimming.md`
- **清理过期包管理器草稿**：移除 `package_managers/` 下许可证误写 MIT、SHA256 占位、版本 0.4.0 的 winget/scoop 草稿；权威清单由 wingetcreate 在 winget-pkgs 生成
- **文档收尾**：新增 `AGENTS.md`（环境事实、硬约束、常用入口与验证命令）；README 清理 Web Add-in、`web_addin` npm、不存在的跨平台测试脚本等失效引用，命令对齐新 Makefile 目标

### 🧹 代码质量

- 源码补全类型标注与 `future annotations`，退出码收口到 `__main__.py`；Ruff 全绿，120 项 pytest 通过

## v0.3.2

> 🌡️ 开尔文（K）温度查询支持 — 编译期烘焙偏移，热路径零额外开销

### ✨ 新增功能

- **`compile_mixture(concentration, temp_unit="C")`**：新增 `temp_unit` 参数，支持 `"C"`（摄氏度，默认）/ `"K"`（开尔文），大小写不敏感（亦接受 `"celsius"` / `"kelvin"`）。同一 `(concentration, temp_unit)` 组合命中独立 LRU 条目
- **`CompiledEGMixture.temp_unit` / `t_offset`**：暴露查询单位与相对 °C 的偏移，便于求解器自检
- **单位偏移编译期烘焙**：`K` 实例的索引原点为 `_T_MIN + 273.15`，`evaluate` / `evaluate_into` / `update_into` / `mu_into` / 单属性方法 / 导数方法的热路径**不引入任何逐元素换算**，性能与摄氏度路径一致（AC-14 性能回归验证）
- **焓反解单位一致**：`temperature_from_h()` 返回温度与 `temp_unit` 一致
- **温度类只读属性单位一致**：`Tmin` / `Tmax` / `freezing_point` / `boiling_point` 均以 `temp_unit` 表示
- **`EGASP.prop(temp, conc, egp_key, temp_unit="C")`**：legacy 单属性查询新增 `temp_unit` 透传
- **`validate.normalize_temp_unit()`**：温度单位规范化纯函数，非法单位 raise `InvalidInputError`

### 🐛 修复

- **`update_into()` / `make_workspace()` 热路径崩溃**：`_temp_index_into()` 中 `np.floor(z, out=int 数组)` 违反 ufunc `same_kind` 转换规则，触发 `UFuncTypeError`。改为借用 `w_out` 作 float 临时区后回写 `idx`，保持零分配语义。该缺陷在摄氏度路径同样存在，此前缺少覆盖测试

### 🧹 代码质量

- Ruff strict mode 全绿，新增 AC-11 ~ AC-14 开尔文回归测试（数值一致、有效域、焓反解、workspace/evaluate_into/mu_into、LRU 分离、性能），共 99 项 pytest 全部通过

## v0.3.1

> ⚡ patch 级优化：单属性 fast path 语义收紧 + Workspace 零分配热路径

### ♻️ 重构与优化

- **`mu_into()` 语义对齐**：壁面粘度 fast path 从检查五物性**公共有效域**改为检查 **mu 自身独立有效域**。即只算 μ 时，不应因 k 在某温度缺失而失败 — 与 `cm.mu(T)` / `_single_eval()` 行为完全一致
- **`PropertyWorkspace.update_into()` 零分配**：新增 `_temp_index_into()` 直接写入 ws.idx / ws.w，消除 `idx` / `w` 临时数组；五属性改为逐属性 `_write_prop()` 调用，避免 fused `(5, N)` 中间数组，热路径堆分配归零

### 🧹 代码质量

- Ruff strict mode 全绿，89 项 pytest 规格测试全部通过

## v0.3.0

> 🧬 单一内核大重构：从"命令行属性查询工具"到"可编译高性能物性内核"

### ✨ 新增功能

- **CompiledEGMixture 高性能物性内核**：预编译固定浓度下的五属性温度表 `(5, 33)`，真正的 NumPy 批量融合求值器，5000 温度点 × 100 次批量性能从约 12ms 降至 **0.26ms**（45× 加速）
- **`compile_mixture(c)` LRU 缓存入口**：相同浓度重复调用零编译开销，节点浓度（0.1~0.9）直接取列，非节点值沿浓度方向双线性插值
- **`temperature_from_h(h)` 焓值反解**：固定浓度下 `h → T` 安全求解，编译阶段自动验证 h 单调性、反解区间外 raise `PropertyOutOfRangeError`
- **`evaluate()` / `evaluate_into()` 批量 API**：一次调用同时拿到 `(5,)` scalar 或 `(5, N)` batch 结果，顺序固定 `[rho, cp, h, k, mu]`
- **`rho()/cp()/h()/k()/mu()` 单属性快捷方法**：支持 scalar 和 ndarray 自动分支，各自独立有效温度域检查
- **导数方法 `drho_dT/dcp_dT/dh_dT/dk_dT/dmu_dT`**：区间内常数导数（legacy-linear 模式）
- **`PropertyWorkspace` 持久属性容器**：为固定网络规模（如 PHEx/MS-FHTN）预分配的热物性容器，`update_into()` 原地填充避免每轮 new 数组
- **`mu_into()` / `make_workspace()` 专用于壁面粘度和网络求解的 fast path**
- **`__version__` 暴露**：`import egasp; egasp.__version__` 可直接读取版本号
- **pytest 规格测试套件 `tests/test_compiled.py`**：89 项覆盖 AC-1 ~ AC-10（mass_fraction 映射、有效域 raise、焓反解安全、NaN/Inf 拒绝、单属性方法、evaluate 形状、legacy ≡ compiled 数值一致、LRU + readonly、批量性能 ≤0.38ms、mu 单位）

### 🧬 架构重构

- **单一计算内核**：`EGASP.prop()` / `EGASP.props()` 内部 **完全委托** `compile_mixture()` — `_cached_prop_single` 等旧 LRU 缓存路径 **全部删除**，整个项目只剩一条计算管线
- **core.py 瘦身 37%**：从 360+ 行压缩到 ~225 行，旧的插值辅助函数、温度/浓度节点重复数组全部移交 compiled/data 模块
- **legacy 数值完全兼容**：使用 git stash 对比验证，新内核 vs 旧 API **max rel diff = 4.5e-16**（数值噪声量级），rho/cp/h/k/mu 五种属性在所有节点浓度和温度点均严格一致
- **导入分离**：核心库 `import egasp` 不再 eager 导入 rich/argparse，CLI 通过 lazy import 在 `python -m egasp` 路径触发；核心 import 时间从 ~1600ms 降至 **< 10ms**
- **数组只读保护**：所有缓存的 `table` / `dtable` / `h_nodes` 在构造后设 `writeable=False`，防止 Python 层误改污染 LRU 缓存

### 🚨 异常体系

- **`EGASPError` 继承自 Exception**，新增 4 种子类：
  - `PropertyOutOfRangeError(query, lo, hi, param)` — 参数超出有效域（温度、浓度、焓值均可）
  - `InvalidInputError(message)` — NaN/Inf / 非有限输入
  - `MissingPropertyDataError(concentration, message)` — 数据库节点缺失
  - `CompilationError(message)` — 编译阶段致命错误（h 非单调、有效区间不连续等）
- **零 `sys.exit` 在核心库**：core/compiled/data 三层不再 `sys.exit(1)`，所有异常统一 raise，由 `__main__.py` / `excel_integration.py` 捕获处理

### ♻️ 重构与优化

- **数据预编译**：`egasp_data.py` 将离散数据表构造为 `_PROPERTY_TABLE` shape `(33, 9, 5)` 不可变 numpy 数组，轴含义 `[温度节点, 浓度节点, 属性索引]`
- **温度节点索引 O(1)**：`_temp_index()` 采用公式 `idx = floor((T - T_MIN) / T_STEP)` 取代 `bisect_left`，零 Python-level 搜索，纯 numpy 广播
- **浓度节点 exact hit**：查询浓度恰为数据库 0.1~0.9 时直接取列，零双线性插值开销
- **公共有效域 + 每属性独立有效域**：`evaluate()` 检查五属性交集有效域，单属性方法检查自身有效域；低温端（-35°C 附近）某些属性缺失自动 raise 清晰的 PropertyOutOfRangeError
- **mu 单位统一 Pa·s**：legacy API 内部自动 `/1000` 转换从 mPa·s 到 Pa·s，compiled 内核与 legacy 对外完全一致
- **fb_props 保持 legacy 路径**：冰点/沸点/质量↔体积转换涉及非单调性数据，独立于 compiled 内核；新增 exact hit 优先查询，不被相邻节点 NaN 阻断

### 🐛 问题修复

- 修复低温端浓度 0.1 / 0.2 下有效域边界错误（旧版在范围内但数据缺失返回 None，新版正确 raise `PropertyOutOfRangeError`）
- 修复 fb 数据行中部分列缺失时（如冰点 NaN）fb_props 提前返回 None 导致相邻节点数值丢失 — 改为 exact hit 优先
- 修复 `_cached_prop_single` / 类属性 dict 等潜在缓存污染源

### 📝 文档完善

- 新增 `docs/refactoring_report.md` — 完整重构总结报告（目标、方案、架构图、性能对比、规格验收、踩坑记录）
- 新增 `docs/api_reference.md` — CompiledEGMixture / compile_mixture / EGASP 完整 API 参考
- README.md 补充新 API 快速上手章节，新增 docs 导航链接

### 🧹 代码质量

- **Ruff strict mode 全绿**：`ruff check src/ tests/ --fix` 零错误零警告，`ruff format` 12 文件全格式化
- 新增依赖：`pytest` / `pytest-benchmark` （dev-dependencies）

## v0.2.2

### ✨ 新增功能
- **焓值（h）查询支持**：EGASP 新增第 5 个可查询物性参数「焓值」（单位 J/kg），数据覆盖温度 -35 ~ 125°C、体积浓度 0.1 ~ 0.9
- **`prop()` 接口扩展**：`egp_key` 新增可选值 `'h'`，支持单温度和 numpy 数组两种查询模式
- **`props()` 接口扩展**：返回元组新增第 9 个元素焓值，完整顺序为 `(mass, volume, freezing, boiling, rho, cp, k, mu, h)`
- **CLI 单温度表格**：新增焓值行，显示单位 J/kg
- **CLI 多温度表格**：新增 Enthalpy 列，数值格式化宽度适配焓值量级（0 ~ 500,000）
- **Excel 集成单属性查询**：`--prop` 新增支持 `h` 和别名 `enthalpy`
- **Excel 集成完整数据查询**：`--full` 模式 JSON 输出新增 `enthalpy` 字段及单位 `J/kg`

### ♻️ 重构与优化
- **数据注册管线**：焓值数据 `eg_h` 通过 `EGP` 字典、`_init_class_data()`、`_array_map` 完整接入现有物性查询管线，复用双线性插值与 LRU 缓存
- **焓值中文映射**：`concentration_type_to_chinese()` 新增 `'h' → '焓值'`，数据缺失警告日志中焓值名称显示正确
- **PropertyResult dataclass 扩展**：`enthalpy: float | None` 字段按物性参数逻辑顺序插入（specific_heat 之后、thermal_conductivity 之前）
- **向后兼容性验证**：使用 git stash 对比确认修改前后 rho/cp/k/mu 四种物性返回值完全一致

### 📝 文档完善
- `excel_integration.py` 中 `PROPERTY_MAP` / `UNIT_MAP` / `ERROR_MESSAGES` / `argparse` 帮助文本同步更新 h 相关提示


## v0.2.0

### ✨ 新增功能
- **多温度查询支持**：命令行工具新增支持一次性查询多个温度值的功能
- **多温度结果展示**：新增 `print_multi_temp_table` 函数，以紧凑表格形式展示多温度查询结果

### 📝 文档完善
- 在 README.md 中新增详细的命令行使用说明
- 添加了单温度查询、多温度查询、交互式模式等使用示例
- 更新了参数说明表格

### 📦 依赖调整
- **移除 openpyxl 依赖**：精简项目依赖，降低安装复杂度

## v0.1.9

### ✨ 新增功能
- 支持传入numpy数组进行物性参数计算
- 新增对`temp`参数传入numpy数组的支持，实现批量计算功能

### ⚡ 优化改进
- 优化了内部计算逻辑，提取单值计算方法 `_prop_single` 以复用代码
- 对于动力粘度单位转换逻辑进行了统一处理

## v0.1.8

### ✨ 新增功能
- 在 EGASP 类中新增 `concentration_type_to_chinese` 静态方法，用于将浓度类型符号转换为中文名称，提升日志和提示的可读性

### ♻️ 重构与优化
- 优化插值逻辑，当数据缺失时返回 None 而非直接退出程序，并增加详细警告日志
- 改进 `_error_exit` 方法，支持可选错误信息参数，避免空消息记录
- 更新 `eg_fb` 数据表中的浓度值格式，统一使用小数形式表示质量浓度和体积浓度
- 在打印表格时添加对 None 值的处理，显示为 "N/A"，提高输出稳定性

### 🐛 问题修复
- 修复导热系数数据中的个别数值错误

## v0.1.7

## ⚡♻️ 重构与优化
- **统一动力粘度单位处理**：将动力粘度（`mu`）的单位转换逻辑整合到插值返回前统一处理，避免重复转换

## v0.1.6

### ✨ 新增功能
- 调整浓度输入格式为小数形式，范围为 0.1 ~ 0.9，默认值为 0.5
- 更新命令行参数 `-qv` 的默认值和范围说明
- 更新交互式输入提示与默认值

### ♻️ 重构与优化
- 修改核心类 EGASP 中浓度范围、步长和插值逻辑以适配小数形式
- 调整输出表格中质量浓度和体积浓度的数值计算，确保正确显示为百分比

### 📝 文档完善
- 更新文档字符串和错误提示信息，明确使用小数形式
- 同步更新帮助文本中的描述，确保用户理解新的输入范围

### ⚠️ 破坏性变更
- 浓度输入格式从百分比（%）形式调整为小数形式（如 0.5 表示 50%）
- 用户需更新调用方式和输入值以适应新的格式要求

## v0.1.5

### ⚡ ♻️ 重构与优化
- **核心类名重构**：将核心类 `EG_ASP_Core` 重命名为 EGASP，提高命名的简洁性和一致性
- **方法命名优化**：
  - get_egasp → props
  - get_props → prop
  - get_fb_props → fb_props
- **代码结构优化**：改进整体代码组织结构，提升可读性和维护性

### 📝 文档完善
- **完善方法文档字符串**：为所有公共方法添加详细的 docstring，包括参数说明、返回值和异常处理描述
- **增强参数说明**：提供更清晰的参数类型和用途说明
- **提升用户体验**：通过完善文档提高库的易用性和可理解性

### ⚠️ 破坏性变更
- 此版本包含非兼容性更新，需要所有调用方同步修改函数引用
- 建议用户更新代码以适应新的类名和方法名

```python
# 旧版本用法
from egasp.egasp_core import EG_ASP_Core

core = EG_ASP_Core()
result = core.get_egasp(...)

# 新版本用法
from egasp.core import EGASP

core = EGASP()
result = core.props(...)
```
## v0.1.4

由于 workflow 配置错误，导致只能跳过该版本

## v0.1.3

### 🐛 修复

- 修复缺少第三方库的问题

## v0.1.2

这一部分详细说明见README

### 🎉新增

- 完成并实现excel调用功能

## v0.1.1

### 🚀 改进

- 改进打包方式，exe文件既可以作为命令行工具也可以直接双击使用

## v0.1.0

### 🐛 修复

- 更改项目名称

## v0.0.9

### 🐛 修复

- 改正检查更新错误

## v0.0.8

### 🐛 修复

- 改正动力粘度单位换算错误
- 改善打印分隔符显示效果

## v0.0.7

### 🐛 修复

- 改正 main 文件中STATE判断的错误

## v0.0.6

### 🐛 修复

- 改正 打包类型错误，将cli工具打包成input工具
- 完善pack.py新增STATE改变工具

## v0.0.5

### ✨ 新增

- 新增 logo 图标
- 新增 build 脚本，用来打包应用程序
- 新增 输入模式 的程序

### 🚀 改进

- 完善版本更新检查功能
- 出错时重复报错

## v0.0.4

### 🚀 改进

- 调整命令行工具的命令

## v0.0.3

### 🚀 改进

- 解决pypi邮箱警告
- 去掉冗余数据
- 调整结果显示效果

## v0.0.2

### ✨ 新增

- 使用bisect模块的bisect_left和bisect_right方法替代原始的全遍历方式
- 新增_find_nearest_nodes辅助函数统一处理节点查找逻辑
- 查找时间复杂度从O(n)优化为O(log n)

### 🚀 改进

- 完善项目结构
- 去掉冗余数据

### 🐛 修复

- 解决更新报错

## v0.0.1

### 🎉 新增

- 基本实现命令行功能。
- 主体查询功能已经实现
- props 完善注释，并且设置好默认值

### 🚀 改进

- props 完善注释，并且设置好默认值
- init 文件完善说明

### 🐛 修复

- 配置好pypi
