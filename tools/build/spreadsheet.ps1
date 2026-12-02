param(
    [ValidateSet('Bridge','Office','All')][string]$Mode = 'All',
    [Parameter(Mandatory)][string]$Payload,
    [string]$Archive,
    [string]$Output = 'dist/spreadsheet-candidate',
    [switch]$Offline
)

$ErrorActionPreference = 'Stop'
$payloadPath = [IO.Path]::GetFullPath($Payload)
$outputPath = [IO.Path]::GetFullPath($Output)
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$option = if ($Offline) { @('--offline') } else { @() }
$extra = if ($Offline) { '--offline' } else { '' }

Push-Location $root
try {
    if ($Mode -ne 'Office') {
        if (-not $Archive) { throw 'Supply the official CPython embeddable ZIP using -Archive.' }
        $zip = (Get-Item -LiteralPath $Archive).FullName
        $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
        $vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
        if (-not $vs) { throw 'MSVC x64 Build Tools were not found.' }
        $command = 'call "' + (Join-Path $vs 'Common7\Tools\VsDevCmd.bat') + '" -arch=x64 -host_arch=x64' +
            ' && uv --no-config run ' + $extra + ' --locked --python 3.15.2 --script tools\build\spreadsheet_prototype.py' +
            ' --output "%EGASP_BUILD_PAYLOAD%" --runtime-archive "%EGASP_BUILD_ARCHIVE%"'
        $process = New-Object Diagnostics.ProcessStartInfo
        $process.FileName = 'cmd.exe'
        $process.Arguments = '/d /v:off /s /c "' + $command + '"'
        $process.UseShellExecute = $false
        $process.EnvironmentVariables['EGASP_BUILD_PAYLOAD'] = $payloadPath
        $process.EnvironmentVariables['EGASP_BUILD_ARCHIVE'] = $zip
        $child = [Diagnostics.Process]::Start($process)
        $child.WaitForExit()
        if ($child.ExitCode) { throw "Bridge build exited $($child.ExitCode)." }
    }
    if ($Mode -ne 'Bridge') {
        $addin = Join-Path $payloadPath 'EGASP.xlam'
        uv --no-config run @option --locked --python 3.15.2 --script tools/build/spreadsheet_xlam.py --output $addin
        if ($LASTEXITCODE) { throw "XLAM build exited $LASTEXITCODE." }
        uv run @option --locked --python 3.15.2 python tools/build/spreadsheet_candidate.py --payload $payloadPath --output $outputPath
        if ($LASTEXITCODE) { throw "Installer build exited $LASTEXITCODE." }
    }
} finally {
    Pop-Location
}
