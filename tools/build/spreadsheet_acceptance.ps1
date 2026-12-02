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

function Invoke-Setup($binary, $step, $arguments, [int]$expectedExit = 0) {
    $log = Join-Path $out "$step.log"
    $options = "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG=`"$log`" $arguments"
    $process = Start-Process -FilePath $binary -ArgumentList $options -Wait -PassThru -WindowStyle Hidden
    if ($process.ExitCode -ne $expectedExit) { throw "$step exited $($process.ExitCode); expected $expectedExit. See $log" }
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
    if ($Profile -eq 'both') {
        $wps = 'HKCU:\Software\Kingsoft\Office\6.0\et\LoadMacros'
        $conflict = Join-Path $out 'rollback-conflict\EGASP.xlam'
        $addin = Join-Path $root 'addin\EGASP.xlam'
        $before = (Get-FileHash -LiteralPath $addin).Hash
        $beforeInventory = (Get-FileHash -LiteralPath $manifest).Hash
        New-ItemProperty -LiteralPath $wps -Name $conflict -Value '1' -PropertyType String | Out-Null
        try {
            Invoke-Setup $setup 'rollback' $target 7
        } finally {
            Remove-ItemProperty -LiteralPath $wps -Name $conflict
        }
        if ((Get-FileHash -LiteralPath $addin).Hash -ne $before -or
            (Get-FileHash -LiteralPath $manifest).Hash -ne $beforeInventory -or
            (Get-Content -LiteralPath $userFile) -ne 'preserve this file') {
            throw 'Rollback did not restore the installed files and user data.'
        }
    }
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
