# 数据分发口径

`src/egasp/data/egw-tp5/`（EGW-TP5 0.1.15）与 `src/egasp/data/egw-sr1/`（EGW-SR1 0.1.4）的 `manifest.json` 都声明：

```json
"distribution": "private_use_only"
```

这意味着数据包只允许在当前私有环境内使用，**不得再分发**。在取得原始数据权利人的明确再分发授权之前，不要把包含这两个目录的 wheel、sdist、Windows 安装器或源码压缩包上传到公开 PyPI、GitHub Release 或其他公开下载渠道。

## 发布前检查

```powershell
uv run python tools/build/check_data_policy.py --public
```

`--public` 模式下只要检测到 `private_use_only` 数据包就返回非零退出码。私有构建可以省略该参数，只打印口径摘要。

## 私有构建注入

若公开分发包需要保持“无数据”形态，可在构建时把数据目录移出仓库，并用环境变量指向私有解包目录：

```powershell
$env:EGASP_TP5_PACKAGE = "D:\private\egw-tp5"
$env:EGASP_SR1_PACKAGE = "D:\private\egw-sr1"
uv build
```

适配层只读这两个目录；没有数据时 `TP5Runtime()` / `SR1Runtime()` 会抛 `FileNotFoundError`，不会静默回退到空表。

## 当前状态

仓库仍把数据副本放在 `src/egasp/data/` 下，`pyproject.toml` 也会把它们收进 wheel/sdist；这是为了本地开发和私有安装器构建。公开发布前必须先完成授权，或改为上面的私有注入流程；不要直接把当前构建产物上传到公开渠道。
