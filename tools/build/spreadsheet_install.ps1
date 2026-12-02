param(
    [Parameter(Mandatory)][ValidateSet('Install', 'Uninstall')][string]$Action,
    [Parameter(Mandatory)][string]$AppDirectory,
    [string]$Payload,
    [string]$LogFile
)

$ErrorActionPreference = 'Stop'
if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
    $nativeShell = Join-Path $env:WINDIR 'Sysnative\WindowsPowerShell\v1.0\powershell.exe'
    $parameters = @('-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', $PSCommandPath)
    foreach ($name in $PSBoundParameters.Keys) {
        $parameters += "-$name"
        $parameters += $PSBoundParameters[$name]
    }
    & $nativeShell @parameters
    exit $LASTEXITCODE
}
function Write-InstallLog($message) {
    if ($LogFile) { Add-Content -LiteralPath $LogFile -Value $message -Encoding UTF8 }
}
trap {
    Write-InstallLog $_.Exception.Message
    exit 1
}
$app = [IO.Path]::GetFullPath($AppDirectory)
$target = Join-Path $app 'addin'
$addin = Join-Path $target 'EGASP.xlam'
$ownership = 'EGASP-LICENSE.txt'
$wpsMacroKey = 'Software\Kingsoft\Office\6.0\et\LoadMacros'

function Get-CompatibleApplications {
    foreach ($id in 'Excel.Application', 'ket.Application') {
        $class = Get-Item -LiteralPath ("Registry::HKEY_CLASSES_ROOT\$id\CLSID") -ErrorAction SilentlyContinue
        if (-not $class) { continue }
        $server = Get-Item -LiteralPath ("Registry::HKEY_CLASSES_ROOT\CLSID\$($class.GetValue(''))\LocalServer32") -ErrorAction SilentlyContinue
        if (-not $server) { continue }
        $command = $server.GetValue('')
        if ($command -notmatch '^"([^"]+)"|^(.+?\.exe)(?:\s|$)') { continue }
        $executable = if ($Matches[1]) { $Matches[1] } else { $Matches[2] }
        $file = [IO.File]::OpenRead($executable)
        $reader = New-Object IO.BinaryReader $file
        try {
            $file.Position = 60
            $file.Position = $reader.ReadInt32()
            if ($reader.ReadUInt32() -eq 0x4550 -and $reader.ReadUInt16() -eq 0x8664) {
                $id
            }
        } finally {
            $reader.Dispose()
        }
    }
}

function Set-Addin($id, $enabled) {
    if ($id -eq 'ket.Application') {
        $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey($wpsMacroKey, $true)
        if ($null -eq $key -and $enabled) {
            $key = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey($wpsMacroKey)
        }
        if ($null -eq $key) { return @{ Exists = $false } }
        try {
            $previous = @{ Exists = $key.GetValueNames() -contains $addin }
            if ($previous.Exists) {
                $previous.Value = $key.GetValue($addin)
                $previous.Kind = $key.GetValueKind($addin)
            }
            if ($enabled) {
                foreach ($name in $key.GetValueNames()) {
                    if ($name -ne $addin -and [IO.Path]::GetFileName($name) -eq 'EGASP.xlam' -and
                        [string]$key.GetValue($name) -eq '1') {
                        throw "WPS already loads a different EGASP.xlam at $name"
                    }
                }
                $key.SetValue($addin, '1', [Microsoft.Win32.RegistryValueKind]::String)
            } elseif ($previous.Exists) {
                $key.DeleteValue($addin, $false)
            }
            return $previous
        } finally {
            $key.Dispose()
        }
    }
    $hostApp = New-Object -ComObject $id
    $workbook = $null
    $entry = $null
    $before = $false
    $officeVersion = $null
    try {
        $hostApp.DisplayAlerts = $false
        $officeVersion = $hostApp.Version
        $workbook = $hostApp.Workbooks.Add()
        foreach ($candidate in $hostApp.AddIns) {
            if ($candidate.FullName -eq $addin) {
                $entry = $candidate
                break
            }
        }
        if ($null -eq $entry -and $enabled) {
            $entry = $hostApp.AddIns.Add($addin, $false)
            if ($entry.FullName -ne $addin) {
                $conflict = $entry.FullName
                $entry = $null
                throw "$id already knows an EGASP.xlam at $conflict. Remove that add-in before installing."
            }
        }
        if ($null -ne $entry) {
            $before = [bool]$entry.Installed
            if ($before -ne $enabled) { $entry.Installed = $enabled }
            if ([bool]$entry.Installed -ne $enabled) { throw "$id did not apply the add-in registration" }
        }
    } catch {
        if ($null -ne $entry) { $entry.Installed = $before }
        throw
    } finally {
        if ($null -ne $workbook) { $workbook.Close($false) }
        $hostApp.Quit()
    }
    if (-not $enabled -and $officeVersion) {
        $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey(
            "Software\Microsoft\Office\$officeVersion\Excel\Add-in Manager", $true
        )
        if ($null -ne $key) {
            try { $key.DeleteValue($addin, $false) } finally { $key.Dispose() }
        }
    }
    return $before
}

function Remove-OwnedDirectory($directory) {
    if (-not (Test-Path -LiteralPath $directory)) { return }
    $info = Get-Item -LiteralPath $directory
    if ($info.Parent.FullName -ne $app -or $info.Attributes -band [IO.FileAttributes]::ReparsePoint -or
        -not (Test-Path -LiteralPath (Join-Path $directory $ownership) -PathType Leaf)) {
        throw "Cannot verify ownership of $directory"
    }
    [IO.Directory]::Delete($info.FullName, $true)
}

function Restore-Registration($states) {
    foreach ($id in $states.Keys) {
        try {
            if ($id -eq 'ket.Application') {
                $previous = $states[$id]
                $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey($wpsMacroKey, $true)
                if ($null -ne $key) {
                    try {
                        if ($previous.Exists) { $key.SetValue($addin, $previous.Value, $previous.Kind) }
                        else { $key.DeleteValue($addin, $false) }
                    } finally {
                        $key.Dispose()
                    }
                }
            } else {
                $null = Set-Addin $id $states[$id]
            }
        } catch {
            Write-Warning "Could not restore registration in ${id}: $_"
        }
    }
}

$ids = @(Get-CompatibleApplications)
Write-InstallLog "PowerShell x64=$([Environment]::Is64BitProcess); hosts=$($ids -join ', ')"
# Excel COM 的 Quit 返回后，后台进程可能还需要数秒释放文件。
foreach ($process in (Get-Process EXCEL,et -ErrorAction SilentlyContinue)) {
    if ($process.MainWindowHandle -ne 0 -or -not $process.WaitForExit(5000)) {
        throw 'Close Excel and WPS Spreadsheet before updating EGASP.'
    }
}
$states = [ordered]@{}

if ($Action -eq 'Uninstall') {
    if (-not (Test-Path -LiteralPath $target)) { exit 0 }
    try {
        foreach ($id in $ids) { $states[$id] = Set-Addin $id $false }
        Remove-OwnedDirectory $target
    } catch {
        Restore-Registration $states
        throw
    }
    exit 0
}

if ($ids.Count -eq 0) { throw 'No compatible Windows x64 Excel or WPS Spreadsheet installation was found.' }
$staging = Join-Path $app ('egasp-stage-' + [guid]::NewGuid())
$backup = Join-Path $app ('egasp-backup-' + [guid]::NewGuid())
$movedOld = $false
$movedNew = $false
try {
    foreach ($name in 'EGASP.xlam', 'egasp_bridge.dll', 'python315.dll', $ownership) {
        if (-not (Test-Path -LiteralPath (Join-Path $Payload $name) -PathType Leaf)) {
            throw "Incomplete installation payload: $name"
        }
    }
    $null = [IO.Directory]::CreateDirectory($staging)
    $null = New-Item -Path (Join-Path $staging $ownership) -ItemType File
    Get-ChildItem -LiteralPath $Payload -Force | Copy-Item -Destination $staging -Recurse -Force
    if (Test-Path -LiteralPath $target) {
        $info = Get-Item -LiteralPath $target
        if ($info.Attributes -band [IO.FileAttributes]::ReparsePoint -or
            -not (Test-Path -LiteralPath (Join-Path $target $ownership) -PathType Leaf)) {
            throw "Cannot verify ownership of $target"
        }
        Move-Item -LiteralPath $target -Destination $backup
        $movedOld = $true
    }
    Move-Item -LiteralPath $staging -Destination $target
    $movedNew = $true
    foreach ($id in $ids) {
        $states[$id] = Set-Addin $id $true
        Write-InstallLog "$id registered"
    }
} catch {
    Restore-Registration $states
    if ($movedNew) { Remove-OwnedDirectory $target }
    if ($movedOld) { Move-Item -LiteralPath $backup -Destination $target }
    throw
} finally {
    if (Test-Path -LiteralPath (Join-Path $staging $ownership)) { Remove-OwnedDirectory $staging }
}
if ($movedOld) { Remove-OwnedDirectory $backup }
