param(
    [Parameter(Mandatory)][string]$Installer,
    [Parameter(Mandatory)][ValidateSet('excel-only','wps-only','both')][string]$Profile,
    [Parameter(Mandatory)][string]$Output
)

$ErrorActionPreference = 'Stop'
$setup = (Get-Item -LiteralPath $Installer).FullName
$out = [IO.Path]::GetFullPath($Output)
if (Test-Path -LiteralPath $out) { throw 'Choose a new acceptance log directory.' }
if (Test-Path -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\EGASP.Spreadsheet_is1') {
    throw 'Run this check in a disposable Office test profile without an existing EGASP installation.'
}
$null = [IO.Directory]::CreateDirectory($out)
$root = Join-Path $out 'installation'
$manifest = Join-Path $root 'addin\.egasp-install.json'
$userFile = Join-Path $root 'addin\acceptance-user-file.txt'
$uninstaller = Join-Path $root 'unins000.exe'
$expected = @{
    'excel-only' = @('Excel.Application')
    'wps-only' = @('ket.Application')
    both = @('Excel.Application', 'ket.Application')
}

function Invoke-Setup($binary, $step, $arguments) {
    $log = Join-Path $out "$step.log"
    $options = "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG=`"$log`" $arguments"
    $process = Start-Process -FilePath $binary -ArgumentList $options -Wait -PassThru -WindowStyle Hidden
    if ($process.ExitCode) { throw "$step exited $($process.ExitCode); see $log" }
}

try {
    $target = "/DIR=`"$root`""
    Invoke-Setup $setup 'install' $target
    $actual = Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
    if (($actual.hosts -join ',') -ne ($expected[$Profile] -join ',')) {
        throw "Detected host set does not match $Profile"
    }
    Set-Content -LiteralPath $userFile -Value 'preserve this file'
    Invoke-Setup $setup 'upgrade' $target
    if ((Get-Content -LiteralPath $userFile) -ne 'preserve this file') { throw 'Upgrade changed user data.' }
    Invoke-Setup $uninstaller 'uninstall' ''
    if ((Test-Path -LiteralPath $manifest) -or (Get-Content -LiteralPath $userFile) -ne 'preserve this file') {
        throw 'Uninstall did not preserve only user data.'
    }
    Invoke-Setup $setup 'reinstall' $target
    if (-not (Test-Path -LiteralPath $manifest)) { throw 'Reinstall did not restore the add-in.' }
    Write-Output "Install, upgrade, uninstall and reinstall passed for $Profile."
} finally {
    if (Test-Path -LiteralPath $uninstaller) { Invoke-Setup $uninstaller 'cleanup' '' }
}
