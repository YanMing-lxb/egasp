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

## v0.3.4（2026-12-18）

> 端点修复、内嵌连续系数模型、熵值支持、计算快路径、热力学一致性与精度包线；TP5 0.1.16、SR1 0.1.5。

### 新增功能

- 新增单物性标量快路径 `EGASP.prop()` / `props()` / `RuntimeAdapter.prop_scalar()`，配合 `State`、`phase()`、`derived()` 结果接口；标量查询不再构造数组，批量查询保留 numpy 向量化路径。
- 新增 `egasp[array]` 可选依赖：仅数组/批量接口需要 numpy，标量库、CLI 与表格桥接只用标准库。
- 新增精度包线文档 `docs/accuracy.md`，记录纯水/纯乙二醇/混合物误差、留出源口径与门禁复现方式。

### 本轮改进

- 重构 TP5 焓熵曲面生成：h/s 由拟合后的 cp 积分构造（`H=h0+∫cp dT`、`S=s0+∫cp/T dT`），`dH/dT` 与 `cp`、`dS/dT` 与 `cp/T` 在 11,182 个内部网格点上最大相对偏差分别为 0.0041% / 0.0037%，修复此前焓熵与比热容不同源导致的一致性偏差。
- 重新评估 k/cp 张量阶数并采用留出源验证的配置（cp 5×4、k 2×2）；相界曲面由 21 节点加密为 114 节点 PCHIP，锚点精确且一阶导数连续。
- SR1 按与 TP5 相同口径重新拟合生成 0.1.5，并在验收流程中加入物理取值域与版本门禁。
- 优化 numpy 批量求值：按基函数分组复用、线程本地缓冲与原地运算；实测 100k 点六物性约 0.25 µs/点，单物性 0.03–0.08 µs/点（原 0.65 / 0.05–0.25 µs/点）。
- 清理 API 与 CLI 契约：模块级 `phase()/derived()` 导出；统一异常携带错误码；CLI JSON 输出全精度数值并增加 `schema_version`，相态无效时显式返回 `null`；`rich` 延迟导入以降低冷启动。
- 精简打包与体积：Python 3.15 保持不变，wheel 由 122.4 KiB 降至 98.1 KiB，Windows 安装程序由 12.7 MB 降至 7.4 MB（私有运行时去 numpy 与未用标准库/依赖裁剪），CLI 冷启动中位数约 102 ms。
- 表格桥接同步 ABI 3 与新版数据；`tools/build/spreadsheet.ps1` 固定官方 PyPI 索引以避免本机镜像导致锁文件误判。
- 精度验收新增包线门禁与相对基线回退阻断：混合物 rho MAPE 0.30%、cp MAPE 2.96%，纯水 cp 对 IF97 MAPE 0.34%，纯乙二醇各物性误差均记入 `reports/accuracy/`；μ 独立实验室不足 3 个，验收中如实标记为未通过。

### 数据与数据包

- 物性数据包 EGW-TP5 升级至 0.1.16，EGW-SR1 升级至 0.1.5；同步更新内嵌模块、校验和与测试金值。

### 表格加载项与说明澄清（2026-12-19）

- 查询面板视觉焕新：统一 Excel/WPS 与离线预览的主题色、字体和布局，按钮改为扁平标签底板加透明文字层；修复 WPS 加载窗体即显示导致模态 `Show` 报 400，并在 `Workbook_Open` 注册 EGASP 公式参数提示。
- 安装器在 `Excel.Application` 被 WPS 接管时从 App Paths 定位真实 Excel 并直接写入启动项注册；表格桥接构建子进程固定 UTF-8 输出，避免中文系统下日志乱码。
- CLI 脚注、API 参考、README 与 docstring 澄清 `h`/`s` 的 25 °C 为显热积分起点而非零点，25 °C 处为随浓度变化的非零基准 `h0`/`s0`。

### 构建入口迁移至 just（2026-12-20）

- 用 `justfile` 替换根目录 `Makefile`：目标保持不变（`build / icon / whl / inswhl / clean / release-build / dryrun / actions / upload / preview`），`just` 默认列出全部目标，`just help` 保留为别名；参数直接透传（`just dryrun --check`、`just preview --no-open`、`just build -Offline`），不再经过 `ARGS=` 字符串转发与 cmd shell。
- `upload` 增加交互确认（非交互环境用 `just --yes upload`）；Windows 下 recipe 统一由 PowerShell 执行。
- 同步更新 README、AGENTS、构建/发布文档、脚本内提示语与预览入口单测中的 `make` 引用。

### 物性参数库收口为两个内嵌模型（2026-12-20）

- 物性参数库只保留 `src/egasp/data/_egw_tp5.py` 与 `src/egasp/data/_egw_sr1.py`：移除 `data/egw-tp5/`、`data/egw-sr1/` 归档目录（manifest/schema/SHA256SUMS/equation 副本）以及独立的 `egw_tp5.py` / `egw_sr1.py` 包装模块。
- `TP5Runtime` / `SR1Runtime` 合并进 `egasp.data.runtime_adapter`，内嵌模型模块首次访问 `_MODEL_MODULE` 时才导入；`compiled.get_runtime()`、顶层懒导出、`tools/build/preview_query_panel.py` 与测试统一改从新位置导入。
- `runtime_adapter.py` 内联原 `_runtime_core.py` 的质量/体积分数换算纯函数；恢复 `data/__init__.py`，保证 `setuptools` 在 `namespaces = false` 下仍能发现 `egasp.data` 子包。
- 重写 `tests/unit/test_data_integrity.py`：改为校验内嵌模型解码、元数据契约、LF 行尾与 `data/` 目录白名单，不再依赖已删除的归档目录。
- 清理旧引用：`pyproject.toml`（`ruff extend-exclude` 改为排除两个生成的 `_egw_*.py`，更新 package-data 注释）、`tools/shared/payload.py`、`.gitattributes`。

### 前期条目：端点修复、连续系数模型与跨平台确定性（2026-12-17）

### 新增功能

- 全链路支持比熵 `s`：Python 适配器、编译表、`EGASP.prop()/props()`、CLI 表格与 JSON、表格桥接 ABI 3（属性编号 10）、Excel/WPS 公式别名 `s`/`entropy` 及查询面板物性卡片。
- 新增 `make preview` 查询面板离线交互预览：生成单个自包含 HTML，无需启动 Excel/WPS 或安装插件即可查看界面与交互效果。

### 本轮改进

- 物性适配层切换至内嵌连续系数模型：`TP5Runtime` 直接解码并调用 `_egw_tp5.py`，`CompiledMixture` 按质量分数/温度直接求值，不再读取旧 runtime npz 或做 21×176 离散表插值；移除质量分级、离散表访问与 `EGASP_*_PACKAGE` 环境变量依赖。
- 优化 Excel/WPS「插入公式」窗体加载与打开速度：常驻窗体和去重初始化、控件引用缓存、设计时样式与 Tab 顺序烘焙、统一重绘、延迟预览、注册表合并存储，并将物性卡片由 Frame 改为轻量 Label。
- 查询面板扩展为 10 项物性（2×5 卡片、480×520 竖长窗口）；内置分组按「单物性 → 热物性 → 相变与浓度 → 全部」排序，卡片、工况输入与实时预览布局同步优化；工程常用与英制单位换算同步支持熵值。
- 精简 Excel/WPS 私有运行时与依赖载荷：跳过 `pygments`/`markdown-it-py`/`mdurl`、NumPy 自测与未用可选子模块、开发头文件/类型桩，排除运行时不需要的网络/TLS、SQLite、XML、压缩等标准库扩展，并重写 `python315.zip` 剔除调试/测试/网络/数据库等未用标准库模块；解压后载荷由约 63 MB 降至约 41 MB，构建自检补充表格输出验证。
- 构建脚本固定官方 PyPI 索引，避免本机镜像环境导致 `uv sync --locked` / `uv export --locked` 误判锁文件过期。

### 修复

- 修正表格帮助页及公式文档中与实际功能不一致的说明，补齐熵值属性、别名与单位换算描述。
- 修复查询面板在非 IP 单位制选择 `°F` 时公式生成与实时预览错误、自定义组大小写重名时下拉框选中异常，以及离线预览中批量写入表头、单值错误处理、重置按钮行为与单元格引用换算不一致的问题。
- 旧辅助函数 `EGASP_BuildFormula` 同步支持 `°F` 输入与 `tf/tb` 输出换算，避免自检路径与正式面板行为分叉。

### 数据与数据包

- 历史版本 0.1.13 曾以 0 °C 为 h/s 零点；当前 TP5 0.1.16 统一为 25 °C 环境参考态叠加离线绝对基准 `h0/s0`（非置零，物理增量取同浓度焓差/熵差），旧 0 °C 基准值不可直接比较。
- 浓度精确节点增加 `1e-3 vol%` 吸附：TP5 95/90/85/80 等端点不再被相邻 100 vol% 空行乘成 NaN。
- 数据包新增 `manifest.json` / `SHA256SUMS` 自校验测试，防止修改数据后忘记同步 hash。
- TP5 0.1.14 修复包内 `RuntimeTable` 在精确温度/浓度节点的零权重 NaN：`sample()`、`at_many()`、`h_from_cp()` 在全表有限节点上不再返回 NaN。
- 两个 reader 统一越界/NaN/Inf 行为：`sample()` / `h_from_cp()` 返回 NaN，`at_many()` 不触发 `astype(int)` 警告；TP5 不再用 `np.clip` 把越界值钳制到端点。
- 数据表数值本身未改动；版本升级仅覆盖 reader 契约变化，manifest、SHA256SUMS 与验收报告已重建。
- TP5 0.1.15 删除 `egw_tp5_derived.npz`；`nu/alpha/Pr` 不再随包分发，需要时由 `rho/mu/cp/k` 按定义现算。
- manifest 删除 `derived_npz` entrypoint 与 `derived.npz` alias；包收敛为纯系数模型 7 文件结构（`manifest.json`、`schema.json`、`README.md`、`SHA256SUMS`、`equation/{model.json,evaluate.py,metrics.json}`），不再携带离散表或 `tables/runtime/**`；`nu/alpha/pr` 由基础物性按定义派生。
- TP5 运行时数值与 0.1.14 逐数组完全一致；本次只改包结构与版本口径，不改物性表。

### API 与 CLI

- 所有浓度入口统一使用 **0–1 小数分数**（`0.5` 表示 50 vol%），`compile_mixture()` / `compile_tp5_mixture()` 与 `EGASP.prop()` / `props()` / `fb_props()` 口径一致。
- `CompiledMixture.evaluate()` 温度超出 -50–125 °C 抛 `PropertyOutOfRangeError`，NaN/Inf 抛 `InvalidInputError`；不再静默钳制到边界。
- `compile_mixture()` 拒绝 NaN/Inf 与 0–1 之外的浓度；TP5 `at()` 对温度越界统一抛 `ValueError`。
- CLI JSON 的 `results` 恒为数组；相态无效或表外格的 NaN/Inf 输出 `null`，不再触发 `json.dumps` 崩溃。
- `RuntimeAdapter.at()` / `at_many()` / `phase()` / `phase_limits()` / `mass_fraction()` / `volume_fraction()` 对 NaN/Inf 统一抛 `InvalidInputError`；有限越界仍抛 `ValueError`。
- `CompiledMixture.evaluate()` 支持二维温度数组并保持 `(n_props, ...)` 形状；`EGASP.prop()` 同步保留输入形状。
- CLI 表格对 None/NaN/Inf 统一显示 `N/A`，与 JSON 的 `null` 一致；交互模式输入 `nan`/`inf` 会重新提示，不再落到通用异常。
- `normalize_query_type()` / `validate_prop_key()` 接受首尾空白与大小写变体。

### 清理与修复

- 删除 `RuntimeAdapter.derived()` 与 `_DERIVED_NPZ` 类常量；不再生成或读取 `derived.npz` sidecar，需要 `nu/alpha/Pr` 时由 `rho/mu/cp/k` 按定义现算。
- `spreadsheet_bridge.evaluate_property()` 在冰点/沸点无有效值时返回 `OUT_OF_RANGE`，不再因 `None + offset` 抛出 TypeError。
- `RuntimeAdapter.mass_fraction()` / `volume_fraction()` 对 NaN/Inf 抛 `InvalidInputError`，对超出 0–1 的分数输入抛 `ValueError`。
- `RuntimeAdapter` 初始化时校验内嵌模型 metadata：六项属性集合、相界锚点形状与单调性、端点密度以及 `h_reference_c`/`s_reference_c` 参考温度；模型损坏或契约不符抛 `RuntimeDataError`。
- 新增完整 `.xlam` 双构建 SHA256 一致性测试，覆盖 pyOpenVBA 生成阶段而不只是 ribbon 阶段。

### 跨平台确定性

- 包内所有文本（JSON/Markdown/Python/CSV/SHA256SUMS）统一 UTF-8 + LF，避免 Windows 默认 CRLF 与 Linux LF 造成字节差异。
- 新增 `.gitattributes`，将 `src/egasp/data/egw-tp5/**` 标记为 `-text`，防止 Git 在 Windows 检出时把包内文本转成 CRLF。
- NPZ 内部 ZIP 与外层 ZIP 均固定条目顺序、1980-01-01 时间戳、`create_system=0` 与固定 `external_attr`；外层 ZIP 改用 `ZIP_STORED`，不依赖 zlib 的跨平台压缩差异；构建链默认使用四物性冻结系数，`--refit` 不进入发布链。
- Windows 与 WSL Linux 对同一包目录按同一规则重建外层 ZIP，SHA256 一致；Windows 连续两次完整重建也得到同一 TP5 ZIP SHA256 `1B805852...6519C0`。回归测试新增无 CRLF、ZIP 元数据与无 derived sidecar 断言。

### 工程与冗余

- `clean.py` 覆盖 `dist/`、根 `build/`、egg-info、pytest/ruff/`__pycache__` 缓存。
- 删除旧版数据产物与旧验收报告；构建仓 0.1.12 归档只保留一份回滚 ZIP。
- `check_actions` 扫描行内 `- uses:`（6/6 引用），升级 `setup-uv@v10.4.2` 与 `setup-go@v7`；`run_command` 对命令不存在返回失败；`ci_dryrun --no-watch/--check` 行为收口。
- schema 校验接入 dev 依赖与数据完整性测试；`.xlam` 固定 ZIP 时间戳；ABI 三处常量新增漂移测试。
- Windows CI 新增 `.xlam` 生成与 `validate_payload` 载荷契约校验，提前发现桥接载荷与源码清单不一致；C 探针与 Python 自检金值新增一致性护栏测试。
- 移除旧数据政策门禁脚本与发布工作流中的公开检查步骤；删除空壳 i18n 工具链、Babel 依赖与 Makefile 四目标。
- 删除未被引用且已失效的 `.github/release-drafter.yml` 配置与 PR 模板标签说明。
- 旧 TP5 `0.1.13` 包、ZIP 与验收报告已删除，只保留 0.1.12 回滚归档。
- 合并等价浓度校验：删除内部 `validate_fb_concentration` 与重复区间常量，CLI 统一走 `validate_concentration()`；补 0–1 边界、NaN/Inf 与越界护栏测试。
- 交互 CLI 局部窄屏 Console 改名，不再遮蔽模块级共享实例；`compile_tp5_mixture()` 快捷入口补齐文档。
- `fb_props()` 对质量↔体积换算结果补有限性检查，NaN/Inf 在边界吸附前收口；`props()` 去除对已吸附体积分数的重复范围校验。
- `run_command()` 解码由 `ignore` 改为 `replace`，等待/线程 join 超时兜底终止并告警；日志保留与截取条数提为命名常量。
- 发布资产清单不符时分别列出缺失与多余文件；无 release 回退标签时按 semver 取最大版本，不再取标签列表首项。
- Release 各 job 开启 uv 缓存；`pypa/gh-action-pypi-publish` 钉到 `v1.14.3`；actionlint 固定 Go `1.26`。
- 编译切片按质量分数/温度直接调用内嵌模型并保持 `(n_props, ...)` 输出形状；`CompiledMixture` 缓存物性名→行号映射，取代线性 `.index()` 查找。
- CLI 核心实例改为在 `main()` 内按所选 dataset 惰性构造；通用异常兜底补一行用户可见提示，详细栈仍只进日志。
- `upload.py` / `manifest.py` / `ci_dryrun.py` 的 git/gh 子进程输出解码补 `errors="replace"`；`ci_dryrun` 要求工作区干净且 HEAD 与远端分支一致，并以触发前的运行 ID 快照识别本次运行（不依赖本机时钟），`--interval` 接线到初始发现轮询；`spreadsheet_bridge.py` 嵌入包缺成员给出明确构建错误，版本/JSON 自检输出解码容错。
- 适配层在初始化时校验 `h_reference_c` / `s_reference_c` 为 25 °C 参考温度（容差 `_REF_TOL`）；API 参考与适配器 docstring 写明两层异常口径：上层越界 `PropertyOutOfRangeError`，原始适配器有限越界裸 `ValueError`。
- 新增金值一致性测试：C 桥接探针、`egasp.exe` 自检与 `spreadsheet_host_probe.py` 的密度/质量分数/焓/熵金值统一对齐当前 TP5 0.1.16 输出，防止构建脚本与测试再次漂移。

### 构建与安装

- Excel/WPS 构建探针与表格帮助改用当前 TP5 0.1.16 金值：50 vol% / 25 °C 密度 1064.73 kg/m³、cp 3368.83 J/(kg·K)、h -187512.96 J/kg（25 °C 参考态 + 离线绝对基准）、k 0.38462 W/(m·K)、mu 0.00345446 Pa·s、tf −37.49 °C、tb 380.79 K、mf 0.527270。
- 移除历史数据包包含的授权/分发限制字段与公开检查流程；内嵌系数模型随主包发布。
- 主仓版本 `0.3.4`，数据副本替换为 `egw-tp5/` 0.1.16 与 `egw-sr1/` 0.1.5；`TP5Runtime` 标签、数据完整性测试与发布说明测试同步更新。
- `docs/api_reference.md` 改为“不再提供 derived sidecar”；新增 `docs/MIGRATION-0.1.15.md`，记录包结构变化与回滚边界。
- 构建期依赖统一并入 `[dependency-groups].dev`（新增 `cffi`、`pywin32`），删除 `spreadsheet_bridge.py.lock` 与 `spreadsheet_host_probe.py.lock`；桥接 DLL、`EGASP.xlam` 与安装器打包共用同一临时锁定环境，不再使用 `--script` / `--with` 临时解析依赖。
- Python 版本统一取自 `.python-version`（3.15.2），构建脚本与 CI/Release 工作流保持一致；`spreadsheet.ps1` 在 uv 锁文件过期等失败场景下输出对应调整提示。

### 发布前复核（扩大检查面）

- 在数据生成仓库 `egasp-property-lab` 的求值器修复：`evaluate()` / `evaluate_checked()` 支持派生量 `nu/alpha/pr`；strict 与非 strict 相界容差统一为 `±1e-9`；重新生成内嵌模块与 coefficient-only 数据包并同步 manifest/SHA256SUMS。
- 修复 TP5 内嵌 `evaluate_many()` / `evaluate_all_many()` 中 `nu/alpha/pr` 的向量化派生路径，并补齐 TP5 运行时缺失的 `_derive_numeric`；回归覆盖标量、批量、strict 与覆盖外 NaN 行为。
- 修复 CLI 多温度表在 80 列终端下被截断的问题：表头改为两行紧凑布局、属性列禁用换行并右对齐数值；新增 80 列 Console 回归测试。
- Python 运行时文件名集中从 `.python-version` 派生（`tools/shared/python_runtime.py`），移除生产代码与工作流中的 `python315` / `3.15.2` 硬编码；C 探针改由编译宏注入 DLL 名，`.xlam` 构建替换 `__EGASP_PYTHON_DLL__` 占位符并校验不残留。
- VBA 加载项移除全部 `*ForTest` / `SelfTest` / `ParseFormulaReport` 测试钩子（86 个过程），构建自检改为拒绝测试符号；`SplitArguments` 跟踪嵌套括号/花括号层级；`InsertBatch` 增加目标区域越界预检并返回 `target_invalid`。
- Release 候选运行校验补充 `head_branch == tag`；修复 `spreadsheet.ps1 -Archive` 相对路径在切换目录后解析错误；`.gitignore` 忽略本地 `records/` 与 `assets/`。
- 数据完整性测试改按 coefficient-only 7 文件布局校验 manifest、SHA256SUMS、LF 换行与归档/内嵌求值一致性；同步修正帮助页、公式文档、快速开始与 API 参考中的覆盖率、参考态、字体与越界说明。

### 继承自未发布批次

- Windows x64 Excel 与 WPS 加载项直接调用 CFFI DLL，复用 Python 数值内核。
- 工作表使用统一的 `EGASP(hOut, basis, conc, [temp], [unit])`，支持摄氏度和开尔文，浓度换算返回小数分数。
- EGASP 功能区提供离线中英文表格帮助。交互安装检测到 32 位 Excel 或 WPS 时会显示提示。
- 安装程序支持简体中文和 English，并提供带图标的 `egasp` 命令、覆盖升级、故障回退及按清单卸载。
- 停止分发旧版 VBA 迁移 7z，移除旧工作簿链接转换功能。
- Windows x64 使用统一的 `egasp-<版本>-windows-x64.exe` 安装程序，停止分发 CLI 便携 ZIP。Python 分发包按同版本发布。
- 修复普通 CLI 的 JSON 输出和表格批量请求的单行错误处理。

### 相界单一口径与输入校验修复（2026-12-20）

- 相界口径收敛：生成仓库 `egasp-property-lab` 的 TP5/SR1 求值器与内嵌模板新增导出 `phase_limits(w, model=None)`（统一按质量分数入口；TP5 保持 `mass_pct` 轴、SR1 按 `vol_pct` 轴），`phase_status`、标量求值与批量掩码共用该实现；重新生成并同步 `_egw_tp5.py` / `_egw_sr1.py`，系数数据块与版本号（TP5 0.1.16、SR1 0.1.5）保持不变。SR1 向量插值补齐 1e-12 锚点吸附，与标量口径一致。
- `RuntimeAdapter.phase_limits()` 改为转调 `model.phase_limits(mass)`，删除适配层维护的 `vol_pct` 插值副本 `_interp_scalar` 与 `bisect` 依赖；构造期校验内嵌模型导出 `phase_limits`。
- 修复相界双口径导致“`state().phase == phase_invalid` 但六物性仍全部有限”的缺陷（原两口径最大偏差：冰点约 5.0×10⁻⁴ °C、沸点约 6.5×10⁻⁴ °C）；新增 `tests/regressions/test_phase_consistency.py` 覆盖相界内外 1e-6 °C 的全入口一致性。
- 输入类型收口：`EGASP.prop()`、`CompiledMixture.evaluate()/to_dict()/prop()` 与 `RuntimeAdapter.at_many()` 拒绝字符串、布尔、复数等非实数温度；`mass_fraction()/volume_fraction()/at()/phase()/phase_limits()` 拒绝布尔与字符串输入，统一抛 `InvalidInputError`。
- `normalize_temp_unit()` 对非字符串（如 `None`）改为抛 `InvalidInputError`，不再泄漏 `AttributeError`。
- CLI `-u K` 越界报错改为按输入单位校验与显示（`温度(K) 25.0 超出有效范围 [223.15, 398.15]`），不再回显换算成 °C 的浮点尾数；交互模式同步。
- 删除 `addin/EGASP_QueryHelpers.bas` 末尾三个未接线的分组持久化空壳函数（`EGASP_GroupPersistSave/Read/Delete`）及孤立注释；`spreadsheet_xlam.py` 构建自检与 `test_spreadsheet_xlam.py` 改为拒绝这些空壳符号。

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
