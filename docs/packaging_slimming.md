# PyInstaller 打包瘦身经验

本文档记录 egasp onedir 二进制与便携 zip 的体积排查方法、分组排除策略、实测不可移除的大块，
以及每一步必须通过的验收门禁。适用于后续维护打包脚本 `tools/build/pack_binary.py` 与
`tools/build/pack_zip.py`。

- 打包模式：PyInstaller `onedir`，`--noupx`，产物 `dist/egasp/egasp.exe` + `dist/egasp/_internal/`
- 便携 zip：`egasp-<ver>-windows-x64.zip`，顶层目录 `egasp/`，嵌套 `egasp/egasp.exe` 与 `_internal/`
- 运行时第三方依赖（`pyproject.toml` `dependencies`）：`rich`、`rich_argparse`、`numpy`，三者均被源码真实导入

---

## 1. 本轮瘦身结果

| 产物 | 基线 | 优化后 | 降幅 |
|-----|------|--------|------|
| `egasp.exe` | 7.80 MB | 3.99 MB | -48.8% |
| `_internal` | 48.85 MB | 35.69 MB | -26.9% |
| 便携 zip | 24.71 MB | 16.70 MB | -32.4% |
| zip 条目数 | 112 | 57 | — |

## 2. 体积构成怎么测（动手排除之前先量化）

不要凭印象删包。先打包一个基线产物，再按下面三步定位最大贡献者。

### 2.1 枚举 `_internal` 目录与大文件

```powershell
$internal = "dist\egasp\_internal"

# 各子目录体积排序
Get-ChildItem $internal -Directory | ForEach-Object {
    $s = (Get-ChildItem $_.FullName -Recurse -File | Measure-Object Length -Sum).Sum
    [PSCustomObject]@{ Name = $_.Name; MB = [math]::Round($s / 1MB, 2) }
} | Sort-Object MB -Descending | Format-Table -AutoSize

# 最大的 10 个文件
Get-ChildItem $internal -Recurse -File |
    Sort-Object Length -Descending | Select-Object -First 10 |
    ForEach-Object { "{0,8:N2} MB  {1}" -f ($_.Length / 1MB), $_.Name }
```

### 2.2 用 PE 导入表探针区分「静态链接」与「动态加载」

体积最大的原生 DLL（如 OpenBLAS）未必被 pyd 静态链接，也可能是运行时 `dlopen`/ctypes 加载。
用 `pefile`（PyInstaller 自带依赖）解析 PE 导入表，判断哪个 pyd/dll 真正链接了它：

```powershell
uv run --no-project python -c "
import pefile, os
internal = r'dist\egasp\_internal'
for f in sorted(__import__('glob').glob(internal + r'\**\*.pyd', recursive=True)) \
       + sorted(__import__('glob').glob(internal + r'\**\*.dll', recursive=True)):
    try:
        pe = pefile.PE(f, fast_load=True)
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_IMPORT']])
        mods = [e.dll.decode().lower() for e in pe.DIRECTORY_ENTRY_IMPORT]
        hit = [m for m in mods if 'openblas' in m or 'crypto' in m or 'ssl' in m]
        if hit: print(os.path.basename(f), '->', hit)
    except Exception:
        pass
"
```

> 注意：PE 导入表里查不到，不代表运行时不需要。numpy 的 BLAS 库常由 C 扩展在加载期
> 动态解析；是否可删必须以「删除后二进制冒烟」为准，不能只看导入表。

### 2.3 读 PyInstaller missing 模块报告

`build/<name>/warn-<name>.txt` 记录被分析到、但找不到的模块，标注了导入方式：

- `top-level`：模块顶层导入，优先级最高，需要核对是否被误排除；
- `delayed / conditional / optional`：函数内或 `try/except` 中的惰性导入，一般可安全排除；
- `excluded module`：已被 `--exclude-module` 排除；
- `numpy._core.*` 这类条目多为 PyInstaller 误报：它们是 C 扩展注册的属性，不是独立 Python 模块。

### 2.4 核对 zip 条目与残留包

```powershell
uv run --no-project python -c "
import zipfile
z = zipfile.ZipFile('egasp-0.3.2-windows-x64.zip')
n = z.namelist()
print('entries:', len(n))
print('exe:', 'egasp/egasp.exe' in n)
for pkg in ('PIL', 'pygments', 'markdown', 'setuptools', 'pytest'):
    print(pkg, any(pkg in x for x in n))
"
```

## 3. 冗余判定：三分类

对每个第三方包/标准库扩展，先归入一类再决定是否排除：

| 分类 | 判定依据 | 处理 |
|-----|---------|------|
| 运行时必需 | `src/egasp` 源码直接 `import`，或被核心 C 扩展加载期依赖 | 保留 |
| 开发期/构建期 | 仅 dev 依赖、打包脚本、测试使用，运行时源码不导入 | `--exclude-module` |
| 可选惰性依赖 | 第三方库的可选功能（Markdown、语法高亮、Jupyter 等），本程序未走该路径 | 确认惰性后排除 |

源码导入盘点示例（`src/egasp` 内第三方导入仅）：

```text
rich            # box / Console / Prompt / Table / RichHandler
rich_argparse   # RichHelpFormatter
numpy           # 数组与插值基础运算
```

## 4. 分组排除清单

排除项集中登记在 `tools/build/pack_binary.py` 的 `exclude_modules` 列表，按组划分。
**每加一组必须重新打包并过门禁**（见第 7 节），失败即回退该组，不连带回退已验证组。

### 4.1 A 组：numpy 未使用子模块

源码只做数组、`searchsorted / floor / clip / min / max / isfinite / empty / zeros_like /
round / where` 等基础运算，不使用随机数、线性代数、FFT、多项式、掩码数组等。

```text
numpy.f2py
numpy.tests
numpy.testing
numpy.ma
numpy.polynomial
numpy.fft
numpy.random
numpy.doc
```

### 4.2 B 组：开发期 / 构建期包

运行时源码不导入，仅 dev 依赖或打包脚本使用：

```text
setuptools
distutils
_distutils_hack
packaging
babel
pytest
pluggy
iniconfig
pytest_benchmark
win32ctypes
pywin32
altgraph
pefile
```

### 4.3 C 组：rich 可选惰性依赖

本程序未使用 `rich.Markdown` / `rich.Syntax` 高亮路径，其可选依赖可不进二进制：

```text
pygments
markdown_it
mdurl
```

> `rich.syntax` / `rich.traceback` 在模块顶层引用 pygments，但属于可选分支；
> 排除后 warn 报告标记为 missing optional，正常打印路径不受影响。

### 4.4 D 组：未使用的标准库扩展

CLI 无网络、无多进程、无 XML/压缩包/哈希/十进制/zstd 读取：

```text
ssl            _ssl
hashlib        _hashlib
multiprocessing _multiprocessing
pyexpat        _wmi
bz2            _bz2
lzma           _lzma
socket         _socket
select
decimal        _decimal
zstd           _zstd
```

### 4.5 已尝试排除、但被回退的项（传递导入链）

下列模块看似未使用，但存在传递导入链，强行排除会在 numpy 初始化时报
`ModuleNotFoundError`，**不要重新加入排除列表**：

| 排除项 | 传递链 | 实测结果 |
|-------|-------|---------|
| `numpy.matrixlib` | `numpy.lib._index_tricks_impl → numpy.matrixlib` | 初始化即 `ModuleNotFoundError` |
| `numpy.linalg` | `numpy.matrixlib.defmatrix → numpy.linalg` | 同上，随 matrixlib 一并保留 |

## 5. 实测不可移除的大块

### 5.1 OpenBLAS（约 19.64 MB）

`numpy.libs/libscipy_openblas64_*.dll` 被 `_multiarray_umath` 在 numpy 导入期加载。
实测删除该 DLL 后二进制直接报：

```text
ImportError: DLL load failed while importing _multiarray_umath: 找不到指定的模块。
```

因此 OpenBLAS 是 numpy 2.5 Windows wheel 的硬性依赖，打包阶段无法剔除。
要进一步压缩只能从依赖层入手（见第 8 节）。

### 5.2 Python 运行时本体与基础扩展

以下属于运行底座，保留：

- `python315.dll`（约 6.94 MB）、`ucrtbase.dll`、`VCRUNTIME140*.dll`、`api-ms-win-*.dll`
- `base_library.zip`（标准库纯 Python 模块归档）
- `unicodedata.pyd`（终端字符串宽度/归一化）、`_ctypes.pyd`（ctypes 桥接，体积小，保留以兜底 numpy 可选路径）
- `msvcp140*.dll`（C++ 运行库）

## 6. 打包脚本加固点

### 6.1 locale 资源按 `.mo` 守卫

`locale/templates/*.pot` 是开发期 i18n 资源，不应进二进制。仅当目录下存在编译产物
`.mo` 时才 `--add-data`：

```python
if locale_dir and locale_dir.exists() and any(locale_dir.rglob("*.mo")):
    args.append(f"--add-data={locale_dir.resolve()}{sep}locale")
```

### 6.2 打包前清理源码 `__pycache__`

源码目录可能残留旧解释器版本（如 `cpython-313/314`）的陈旧字节码，随 `--add-data`
带进 `_internal/data`。打包前先删除数据目录的 `__pycache__`：

```python
if data_dir and data_dir.exists():
    delete_folder(data_dir / "__pycache__")
    args.append(f"--add-data={data_dir.resolve()}{sep}data")
```

### 6.3 图标与数据资源

`data/egasp.ico` 是运行时数据资源，必须随 `data/` 一起打包；`--icon=` 仅控制
Windows 可执行文件图标，两者不要混淆。

## 7. 验收门禁（每组排除后必过）

1. **静态检查**：`uv run --with ruff ruff check src tools tests`
2. **单元/集成测试**：`uv run pytest -q`（当前基线 120 passed）
3. **编译检查**：`uv run python -m compileall -q src/egasp`
4. **二进制冒烟**（`dist/egasp/egasp.exe`）：
   - `--version` 输出版本号，退出码 0；
   - `--format json 25` 结果数值正确；
   - 多温度表 `10 20 30` 正常；
   - K 单位 `-u K 298.15 --format json` 换算正确；
   - 越界温度（如 `200`）退出码 1 并给出范围错误；
   - Excel 旁路：`--excel --single --temp 25 --type volume --value 0.5 --prop rho --json` 返回 `success: true`。
5. **wheel 核对**：`uv build` 成功，wheel `Requires-Dist` 运行时仅
   `rich / rich_argparse / numpy`，dev/excel 依赖进入对应 extra。
6. **产物核对**：`_internal` 不含已排除的开发期包与可选依赖目录；图标在位。

任一门禁失败：回退当前组排除项，重新打包复测；不要在未验证的情况下保留排除。

## 8. 后续可选方向（本轮未做）

- **numpy → 纯标准库插值重构**：固定小表（33 温度节点 × 5 物性 × 9 浓度）的线性插值
  可用标准库浮点数组实现，理论上可去掉 numpy 与 OpenBLAS 这两个最大块。但属于热路径
  大改，必须先过 AC-7 数值一致性（legacy 与 compiled 全参数 `allclose`）与 AC-9 批量
  性能基线，单独立项评估。
- **UPX 压缩**：当前 `--noupx`，规避系统 DLL `NotCompressibleException` 大段告警，也避免
  杀软误报与可移植性问题。若重新评估 UPX，需在干净环境验证杀毒误报与压缩后启动表现。
- **onefile 布局**：当前保持 onedir，与 winget `NestedInstallerType: portable` 的嵌套
  目录约定一致；改 onefile 会改变解压/启动模型，需同步调整 `pack_zip.py` 与清单。

## 9. 常见坑

- **传递导入链看不见**：顶层没直接 `import` 不代表安全，子模块内部可能再导入。
  排除后若初始化报 `ModuleNotFoundError`，沿报错链回溯传递依赖，回退相关项。
- **动态加载不进 PE 导入表**：导入表探针查不到 ≠ 不需要；以删除后冒烟为准。
- **warn 误报**：`numpy._core.*`、`collections.abc`、POSIX 专属模块（`pwd/grp/termios`
  等）在 Windows 产物中多为误报，不影响运行。
- **陈旧字节码**：多解释器环境下 `__pycache__` 会残留旧版本 `.pyc`，打包前清理，避免
  把无用字节码塞进数据目录。
- **开发期依赖不要进运行时**：`pyproject.toml` 运行时 `dependencies` 只放源码真实导入
  的包；测试/打包工具链依赖放 dev 两处列表，由 `tests/unit/test_packaging.py` 护栏校验一致。
