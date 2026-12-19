param(
    [ValidateSet('Bridge','Installer','All')][string]$Mode = 'All',
    [string]$Payload,
    [string]$Archive,
    [string]$Output = 'dist',
    [switch]$Offline
)

$ErrorActionPreference = 'Stop'
if (-not $Payload) {
    if ($Mode -ne 'All') { throw 'Bridge 或 Installer 模式必须通过 -Payload 指定载荷目录。' }
    $Payload = Join-Path 'dist' ('spreadsheet-build-' + [guid]::NewGuid().ToString('N'))
}
$payloadPath = [IO.Path]::GetFullPath($Payload)
$outputPath = [IO.Path]::GetFullPath($Output)
$archivePath = if ($Archive) { [IO.Path]::GetFullPath($Archive) } else { '' }
if ($Archive -and -not (Test-Path -LiteralPath $archivePath -PathType Leaf)) {
    throw "未找到嵌入运行时压缩包：$Archive"
}
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$uvCommand = Get-Command uv.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $uvCommand) { throw '未找到 uv.exe，请先安装 uv 并加入 PATH（https://docs.astral.sh/uv/）。' }
$uv = $uvCommand.Source
# 构建所用 CPython 版本统一取自仓库根的 .python-version（与 CI、uv 构建环境一致）。
$pythonVersion = (Get-Content -LiteralPath (Join-Path $root '.python-version') -Raw).Trim()
if (-not $pythonVersion) { throw '无法从 .python-version 读取构建所用 CPython 版本。' }
$pythonVersionPattern = [regex]::Escape($pythonVersion)

function Get-UvFailureHint {
    # 根据 uv 的报错文本匹配对应的调整提示；未命中已知模式时返回 $null。
    param([string]$Log)
    if (-not $Log) { return $null }
    $rules = @(
        @{
            Pattern = 'needs to be updated, but .?--(locked|check).? was provided|lockfile .* (out of date|is outdated)'
            Hint    = 'uv.lock 与 pyproject.toml 的依赖声明不一致：先在项目根目录执行 `uv lock` 更新并提交 uv.lock，再重新运行 make build；若本次未改动依赖，检查是否误改了 pyproject.toml 的依赖或版本约束。'
        },
        @{
            Pattern = "No interpreter found|Failed to find.*Python|cpython-$pythonVersionPattern-.*not found|Python $pythonVersionPattern.*not (found|installed|available)"
            Hint    = '缺少 CPython {0}：先执行 `uv python install {0}` 安装解释器，再重新运行 make build。' -f $pythonVersion
        },
        @{
            Pattern = '(?i)offline.*(cache|not found)|not found in.*cache|No solution found.*offline'
            Hint    = '离线构建缺少本地缓存：去掉 -Offline 参数（或取消 UV_OFFLINE）后联网重试，或先联网同步一次依赖再离线构建。'
        },
        @{
            Pattern = '(?i)failed to fetch|error sending request|dns error|tcp connect error|network.*unreachable|operation timed out'
            Hint    = '网络请求失败：检查网络或代理后重试；若依赖已缓存，可改用 -Offline 离线构建。'
        },
        @{
            Pattern = '(?i)Access is denied|being used by another process|拒绝访问|另一个程序正在使用'
            Hint    = '目标文件被占用或权限不足：关闭正在运行的 Excel/WPS 及占用构建产物的进程，确认对 dist/ 和临时目录有写权限后重试。'
        }
    )
    foreach ($rule in $rules) {
        if ($Log -match $rule.Pattern) { return $rule.Hint }
    }
    return $null
}
$offlineBuild = $Offline -or $env:UV_OFFLINE -in @('1', 'true', 'yes', 'on')
# uv.lock 以官方 PyPI 为源；固定索引，避免本机镜像环境导致 --locked 误判。
$projectOptions = @('--python', $pythonVersion, '--default-index', 'https://pypi.org/simple')
if ($offlineBuild) { $projectOptions += '--offline' }
$offlineArg = if ($offlineBuild) { ' --offline' } else { '' }

Push-Location $root
$buildEnv = $null
$previousBuildEnv = $env:UV_PROJECT_ENVIRONMENT
try {
    if ($Mode -ne 'Bridge' -and -not (Get-Command ISCC.exe -CommandType Application -ErrorAction SilentlyContinue)) {
        throw '未找到 ISCC.exe，请先安装 Inno Setup 6.5+ 并加入 PATH。'
    }
    $vs = $null
    if ($Mode -ne 'Installer') {
        Write-Output "==> 构建桥接 DLL 与私有运行时（CPython $pythonVersion 嵌入包）…"
        $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
        $vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
        if (-not $vs) { throw '未找到 MSVC x64 生成工具（Visual Studio Build Tools，需含 VC.Tools.x86.x64 组件）。' }
    }
    # 构建期依赖统一由 pyproject.toml 的 dev 组与 uv.lock 锁定；临时环境隔离，避免修改开发者当前 .venv。
    $buildEnv = Join-Path ([IO.Path]::GetTempPath()) ('egasp-build-venv-' + [guid]::NewGuid().ToString('N'))
    $env:UV_PROJECT_ENVIRONMENT = $buildEnv
    # 捕获 uv 输出，失败时按报错内容给出对应的调整提示（同时保持原样回显）。
    $syncLog = @()
    $syncExit = 0
    $previousEap = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $syncLog = & $uv sync --locked --inexact --no-install-project @projectOptions 2>&1 | ForEach-Object {
            if ($_ -is [Management.Automation.ErrorRecord]) { $_.Exception.Message } else { "$_" }
        }
        $syncExit = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previousEap
    }
    $syncLog | ForEach-Object { Write-Output $_ }
    if ($syncExit) {
        $message = "无法准备锁定的构建环境（退出码 $syncExit）。"
        $hint = Get-UvFailureHint -Log ($syncLog -join "`n")
        if ($hint) { $message += "`n调整提示：$hint" }
        throw $message
    }
    $buildPython = Join-Path $buildEnv 'Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $buildPython -PathType Leaf)) {
        throw "未找到 uv 构建环境的 Python 解释器：$buildPython"
    }
    if ($Mode -ne 'Installer') {
        $runtimeSite = & $buildPython -c "import sysconfig; print(sysconfig.get_path('purelib'))"
        if ($LASTEXITCODE -or -not (Test-Path -LiteralPath $runtimeSite -PathType Container)) {
            throw '未找到 uv 构建环境的 site-packages。'
        }
        # 子进程用自己的隐藏控制台并固定为 UTF-8 代码页：MSVC 工具（GBK/UTF-8 随代码页变化）
        # 与 Python 3.15（默认 UTF-8 模式，向管道写 UTF-8）输出一致，也避免改动用户终端代码页。
        $command = 'chcp 65001>nul && call "' + (Join-Path $vs 'Common7\Tools\VsDevCmd.bat') + '" -arch=x64 -host_arch=x64' +
            ' && "' + $buildPython + '" tools\build\spreadsheet_bridge.py' +
            ' --output "%EGASP_BUILD_PAYLOAD%" --runtime-site "%EGASP_BUILD_RUNTIME_SITE%"' + $offlineArg
        if ($Archive) { $command += ' --runtime-archive "%EGASP_BUILD_ARCHIVE%"' }
        $process = New-Object Diagnostics.ProcessStartInfo
        $process.FileName = 'cmd.exe'
        $process.Arguments = '/d /v:off /s /c "' + $command + '"'
        $process.UseShellExecute = $false
        $process.CreateNoWindow = $true
        $process.RedirectStandardOutput = $true
        $process.RedirectStandardError = $true
        # 重定向管道也按 UTF-8 解码；Windows PowerShell 5.1 默认按控制台代码页（中文系统为 GBK）解码会乱码。
        $utf8 = [System.Text.UTF8Encoding]::new($false)
        $process.StandardOutputEncoding = $utf8
        $process.StandardErrorEncoding = $utf8
        $process.EnvironmentVariables['PYTHONUTF8'] = '1'
        $process.EnvironmentVariables['PYTHONIOENCODING'] = 'utf-8'
        $process.EnvironmentVariables['EGASP_BUILD_PAYLOAD'] = $payloadPath
        $process.EnvironmentVariables['EGASP_BUILD_RUNTIME_SITE'] = $runtimeSite
        $process.EnvironmentVariables['UV_PROJECT_ENVIRONMENT'] = $buildEnv
        $process.EnvironmentVariables['UV_DEFAULT_INDEX'] = 'https://pypi.org/simple'
        if ($Archive) { $process.EnvironmentVariables['EGASP_BUILD_ARCHIVE'] = $archivePath }
        $child = [Diagnostics.Process]::Start($process)
        # 异步读取两路输出，避免缓冲区写满导致子进程阻塞。
        $childStdout = $child.StandardOutput.ReadToEndAsync()
        $childStderr = $child.StandardError.ReadToEndAsync()
        $child.WaitForExit()
        $childLog = (@($childStdout.Result, $childStderr.Result) | Where-Object { $_ }) -join "`n"
        if ($childLog) { Write-Output $childLog.TrimEnd() }
        if ($child.ExitCode) {
            $message = "桥接 DLL / 私有运行时构建失败（退出码 $($child.ExitCode)）。"
            $hint = Get-UvFailureHint -Log $childLog
            if ($hint) { $message += "`n调整提示：$hint" }
            throw $message
        }
    }
    if ($Mode -ne 'Bridge') {
        $addin = Join-Path $payloadPath 'EGASP.xlam'
        $addinArgs = @('tools/build/spreadsheet_xlam.py', '--output', $addin)
        if ($Mode -eq 'Installer') { $addinArgs += '--replace' }
        & $buildPython @addinArgs
        if ($LASTEXITCODE -or -not (Test-Path -LiteralPath $addin)) { throw "EGASP.xlam 加载项生成失败（退出码 $LASTEXITCODE）。" }
        & $buildPython tools/build/spreadsheet_candidate.py --payload $payloadPath --output $outputPath
        if ($LASTEXITCODE -or -not (Test-Path -LiteralPath $outputPath -PathType Container)) {
            throw "安装程序打包失败（退出码 $LASTEXITCODE）。"
        }
    }
    Write-Output "✓ 构建完成；中间载荷目录：$payloadPath"
} finally {
    if ($null -eq $previousBuildEnv) {
        Remove-Item Env:UV_PROJECT_ENVIRONMENT -ErrorAction SilentlyContinue
    } else {
        $env:UV_PROJECT_ENVIRONMENT = $previousBuildEnv
    }
    if ($buildEnv -and (Test-Path -LiteralPath $buildEnv)) {
        Remove-Item -LiteralPath $buildEnv -Recurse -Force -ErrorAction SilentlyContinue
    }
    Pop-Location
}
