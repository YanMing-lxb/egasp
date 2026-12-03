param(
    [ValidateSet('Bridge','Installer','All')][string]$Mode = 'All',
    [string]$Payload,
    [string]$Archive,
    [string]$Output = 'dist',
    [switch]$Offline
)

$ErrorActionPreference = 'Stop'
if (-not $Payload) {
    if ($Mode -ne 'All') { throw 'Supply -Payload in Bridge or Installer mode.' }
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
    if ($Mode -ne 'Installer') {
        $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
        $vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
        if (-not $vs) { throw 'MSVC x64 Build Tools were not found.' }
        $command = 'call "' + (Join-Path $vs 'Common7\Tools\VsDevCmd.bat') + '" -arch=x64 -host_arch=x64' +
            # 第一段 $offlineArg 是 uv run 的离线开关；第二段是传给 bridge 脚本的 --offline 参数
            ' && uv --no-config run' + $offlineArg + ' --locked --python 3.15.2 --script tools\build\spreadsheet_bridge.py' +
            ' --output "%EGASP_BUILD_PAYLOAD%"' + $offlineArg
        if ($Archive) { $command += ' --runtime-archive "%EGASP_BUILD_ARCHIVE%"' }
        $process = New-Object Diagnostics.ProcessStartInfo
        $process.FileName = 'cmd.exe'
        $process.Arguments = '/d /v:off /s /c "' + $command + '"'
        $process.UseShellExecute = $false
        $process.EnvironmentVariables['EGASP_BUILD_PAYLOAD'] = $payloadPath
        if ($Archive) { $process.EnvironmentVariables['EGASP_BUILD_ARCHIVE'] = (Get-Item -LiteralPath $Archive).FullName }
        $child = [Diagnostics.Process]::Start($process)
        $child.WaitForExit()
        if ($child.ExitCode) { throw "Bridge build exited $($child.ExitCode)." }
    }
    if ($Mode -ne 'Bridge') {
        $addin = Join-Path $payloadPath 'EGASP.xlam'
        $addinArgs = $run + @('--locked', '--script', 'tools/build/spreadsheet_xlam.py', '--output', $addin)
        & $uv @addinArgs
        if ($LASTEXITCODE -or -not (Test-Path -LiteralPath $addin)) { throw "XLAM build failed ($LASTEXITCODE)." }
        $installerArgs = $run + @(
            '--no-project', 'python', 'tools/build/spreadsheet_candidate.py', '--payload', $payloadPath, '--output', $outputPath
        )
        & $uv @installerArgs
        if ($LASTEXITCODE -or -not (Test-Path -LiteralPath $outputPath -PathType Container)) {
            throw "Installer build failed ($LASTEXITCODE)."
        }
    }
    Write-Output "Spreadsheet payload: $payloadPath"
} finally {
    Pop-Location
}
