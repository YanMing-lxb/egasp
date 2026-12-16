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
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$uv = (Get-Command uv.exe -CommandType Application | Select-Object -First 1).Source
$run = @('--no-config', 'run', '--python', '3.15.2')
$offlineBuild = $Offline -or $env:UV_OFFLINE -in @('1', 'true', 'yes', 'on')
if ($offlineBuild) { $run += '--offline' }
$offlineArg = if ($offlineBuild) { ' --offline' } else { '' }

Push-Location $root
try {
    if ($Mode -ne 'Bridge' -and -not (Get-Command ISCC.exe -CommandType Application -ErrorAction SilentlyContinue)) {
        throw '未找到 ISCC.exe，请先安装 Inno Setup 6.5+ 并加入 PATH。'
    }
    if ($Mode -ne 'Installer') {
        Write-Output '==> 构建桥接 DLL 与私有运行时（CPython 3.15.2 嵌入包）…'
        $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
        $vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
        if (-not $vs) { throw '未找到 MSVC x64 生成工具（Visual Studio Build Tools，需含 VC.Tools.x86.x64 组件）。' }
        $projectOptions = @('--python', '3.15.2')
        if ($offlineBuild) { $projectOptions += '--offline' }
        # 构建依赖放在独立临时环境中，避免修改开发者当前 .venv（卸载 dev 依赖）。
        $buildEnv = Join-Path ([IO.Path]::GetTempPath()) ('egasp-build-venv-' + [guid]::NewGuid().ToString('N'))
        $previousBuildEnv = $env:UV_PROJECT_ENVIRONMENT
        try {
            $env:UV_PROJECT_ENVIRONMENT = $buildEnv
            & $uv sync --locked --inexact --no-dev --no-install-project @projectOptions
            if ($LASTEXITCODE) { throw "无法准备锁定的运行依赖（退出码 $LASTEXITCODE）。" }
            $runtimeSite = & $uv run --no-sync @projectOptions python -c "import sysconfig; print(sysconfig.get_path('purelib'))"
            if ($LASTEXITCODE -or -not (Test-Path -LiteralPath $runtimeSite -PathType Container)) {
                throw '未找到 uv 构建环境的 site-packages。'
            }
            $command = 'call "' + (Join-Path $vs 'Common7\Tools\VsDevCmd.bat') + '" -arch=x64 -host_arch=x64' +
                # 第一段 $offlineArg 是 uv run 的离线开关；第二段是传给 bridge 脚本的 --offline 参数
                ' && uv --no-config run' + $offlineArg + ' --locked --python 3.15.2 --script tools\build\spreadsheet_bridge.py' +
                ' --output "%EGASP_BUILD_PAYLOAD%" --runtime-site "%EGASP_BUILD_RUNTIME_SITE%"' + $offlineArg
            if ($Archive) { $command += ' --runtime-archive "%EGASP_BUILD_ARCHIVE%"' }
            $process = New-Object Diagnostics.ProcessStartInfo
            $process.FileName = 'cmd.exe'
            $process.Arguments = '/d /v:off /s /c "' + $command + '"'
            $process.UseShellExecute = $false
            $process.EnvironmentVariables['EGASP_BUILD_PAYLOAD'] = $payloadPath
            $process.EnvironmentVariables['EGASP_BUILD_RUNTIME_SITE'] = $runtimeSite
            $process.EnvironmentVariables['UV_PROJECT_ENVIRONMENT'] = $buildEnv
            if ($Archive) { $process.EnvironmentVariables['EGASP_BUILD_ARCHIVE'] = (Get-Item -LiteralPath $Archive).FullName }
            $child = [Diagnostics.Process]::Start($process)
            $child.WaitForExit()
            if ($child.ExitCode) { throw "桥接 DLL / 私有运行时构建失败（退出码 $($child.ExitCode)）。" }
        } finally {
            if ($null -eq $previousBuildEnv) {
                Remove-Item Env:UV_PROJECT_ENVIRONMENT -ErrorAction SilentlyContinue
            } else {
                $env:UV_PROJECT_ENVIRONMENT = $previousBuildEnv
            }
            if (Test-Path -LiteralPath $buildEnv) {
                Remove-Item -LiteralPath $buildEnv -Recurse -Force -ErrorAction SilentlyContinue
            }
        }
    }
    if ($Mode -ne 'Bridge') {
        $addin = Join-Path $payloadPath 'EGASP.xlam'
        $pyOpenVba = & $uv @run --no-project python -c "import pathlib, tomllib; config = tomllib.loads(pathlib.Path('pyproject.toml').read_text(encoding='utf-8')); print(next(dep for dep in config['dependency-groups']['dev'] if dep.lower().startswith('pyopenvba>=')))"
        if ($LASTEXITCODE -or -not $pyOpenVba) { throw '无法读取 pyproject.toml 的 dev 分组中的 pyOpenVBA 声明。' }
        $addinArgs = $run + @('--no-project', '--with', $pyOpenVba, 'python', 'tools/build/spreadsheet_xlam.py', '--output', $addin)
        if ($Mode -eq 'Installer') { $addinArgs += '--replace' }
        & $uv @addinArgs
        if ($LASTEXITCODE -or -not (Test-Path -LiteralPath $addin)) { throw "EGASP.xlam 加载项生成失败（退出码 $LASTEXITCODE）。" }
        $installerArgs = $run + @(
            '--no-project', 'python', 'tools/build/spreadsheet_candidate.py', '--payload', $payloadPath, '--output', $outputPath
        )
        & $uv @installerArgs
        if ($LASTEXITCODE -or -not (Test-Path -LiteralPath $outputPath -PathType Container)) {
            throw "安装程序打包失败（退出码 $LASTEXITCODE）。"
        }
    }
    Write-Output "✓ 构建完成；中间载荷目录：$payloadPath"
} finally {
    Pop-Location
}
