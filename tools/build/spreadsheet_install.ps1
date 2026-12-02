param(
    [Parameter(Mandatory)][ValidateSet('Install', 'Uninstall')][string]$Action,
    [Parameter(Mandatory)][string]$AppDirectory,
    [string]$Payload,
    [string]$Version,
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
    if ($LogFile) {
        $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($LogFile))
        Add-Content -LiteralPath $LogFile -Value $message -Encoding UTF8
    }
}
trap {
    Write-InstallLog $_.Exception.Message
    exit 1
}
$app = [IO.Path]::GetFullPath($AppDirectory)
$target = Join-Path $app 'addin'
$addin = Join-Path $target 'EGASP.xlam'
$ownership = 'EGASP-LICENSE.txt'
$inventoryName = '.egasp-install.json'
$wpsMacroKey = 'Software\Kingsoft\Office\6.0\et\LoadMacros'

function Get-CompatibleApplications {
    foreach ($id in 'Excel.Application', 'ket.Application') {
        $label = if ($id -eq 'ket.Application') { 'WPS Spreadsheet' } else { 'Microsoft Excel' }
        $class = Get-Item -LiteralPath ("Registry::HKEY_CLASSES_ROOT\$id\CLSID") -ErrorAction SilentlyContinue
        if (-not $class) {
            Write-InstallLog "${label}: not detected."
            continue
        }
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
            } else {
                Write-InstallLog "${label}: detected, but requires an x64 installation."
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
        $info.Name -notmatch '^egasp-(stage|backup)-[0-9a-f-]{36}$') {
        throw "Cannot verify ownership of $directory"
    }
    [IO.Directory]::Delete($info.FullName, $true)
}

function Get-TreeFiles([string]$root) {
    $rootInfo = Get-Item -LiteralPath $root -Force
    if (-not $rootInfo.PSIsContainer -or ($rootInfo.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Invalid installation directory: $root"
    }
    foreach ($entry in Get-ChildItem -LiteralPath $root -Force) {
        if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "Refusing to follow a reparse point: $($entry.FullName)"
        }
        if ($entry.PSIsContainer) { Get-TreeFiles $entry.FullName }
        else { $entry.FullName }
    }
}

function Copy-UnmanagedFiles([string]$directory, [string]$previous, $inventory) {
    $null = [IO.Directory]::CreateDirectory($directory)
    foreach ($file in (Get-TreeFiles $previous)) {
        $relative = $file.Substring($previous.Length + 1)
        if ($relative -eq $inventoryName -or $inventory.files -contains $relative) { continue }
        $destination = Join-Path $directory $relative
        if (Test-Path -LiteralPath $destination) { throw "An unmanaged file conflicts with the new package: $relative" }
        $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($destination))
        Copy-Item -LiteralPath $file -Destination $destination
    }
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
$installing = $Action -eq 'Install'
if ($installing -and $ids.Count -eq 0) { throw 'No compatible Windows x64 Excel or WPS Spreadsheet installation was found.' }
$stagedFiles = @()
if ($installing) {
    if ($Version -notmatch '^\d+\.\d+\.\d+$') { throw 'Missing package version.' }
    foreach ($name in 'EGASP.xlam', 'egasp_bridge.dll', 'python315.dll', $ownership) {
        if (-not (Test-Path -LiteralPath (Join-Path $Payload $name) -PathType Leaf)) {
            throw "Incomplete installation payload: $name"
        }
    }
    $Payload = (Get-Item -LiteralPath $Payload).FullName
    $stagedFiles = @(Get-TreeFiles $Payload | ForEach-Object { $_.Substring($Payload.Length + 1) })
    if ($stagedFiles -contains $inventoryName) { throw 'Package contains a reserved inventory name.' }
}
$inventory = @{ files = @(); hosts = @() }
if (Test-Path -LiteralPath $target) {
    $existing = Get-Item -LiteralPath $target -Force
    if (-not $existing.PSIsContainer -or ($existing.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Invalid installation directory: $target"
    }
    $oldInventory = Join-Path $target $inventoryName
    if (Test-Path -LiteralPath $oldInventory -PathType Leaf) {
        $inventory = Get-Content -LiteralPath $oldInventory -Raw | ConvertFrom-Json
        if ($inventory.schema -ne 1 -or $inventory.files -notcontains $ownership) {
            throw 'Installation inventory is invalid.'
        }
    } elseif ($installing -and (Test-Path -LiteralPath (Join-Path $target $ownership) -PathType Leaf)) {
        # 无清单旧版只接管新版也拥有的路径，其余文件保留。
        $inventory.files = $stagedFiles
    } elseif ($installing) {
        # 卸载后可能仅剩用户文件。
        $inventory.files = @()
    } elseif (Test-Path -LiteralPath (Join-Path $target $ownership) -PathType Leaf) {
        throw 'This older installation has no inventory. Upgrade before uninstalling it.'
    } else {
        exit 0
    }
} elseif (-not $installing) {
    exit 0
}
$staging = Join-Path $app ('egasp-stage-' + [guid]::NewGuid())
$backup = Join-Path $app ('egasp-backup-' + [guid]::NewGuid())
$movedOld = $false
$movedNew = $false
try {
    $null = [IO.Directory]::CreateDirectory($staging)
    if ($installing) {
        Get-ChildItem -LiteralPath $Payload -Force | Copy-Item -Destination $staging -Recurse -Force
    }
    if (-not $installing) {
        foreach ($id in $inventory.hosts) {
            if ($id -eq 'ket.Application' -or $ids -contains $id) { $states[$id] = Set-Addin $id $false }
        }
    }
    if (Test-Path -LiteralPath $target) {
        Move-Item -LiteralPath $target -Destination $backup
        $movedOld = $true
        Copy-UnmanagedFiles $staging $backup $inventory
    }
    if ($installing -or (Get-ChildItem -LiteralPath $staging -Force | Select-Object -First 1)) {
        Move-Item -LiteralPath $staging -Destination $target
        $movedNew = $true
    }
    if ($installing) {
        foreach ($id in $ids) {
            $states[$id] = Set-Addin $id $true
            $label = if ($id -eq 'ket.Application') { 'WPS Spreadsheet' } else { 'Microsoft Excel' }
            Write-InstallLog "$label (x64): registered; restart to load EGASP."
        }
        @{ schema = 1; version = $Version; files = $stagedFiles; hosts = $ids } |
            ConvertTo-Json -Depth 3 | Set-Content -LiteralPath (Join-Path $target $inventoryName) -Encoding UTF8
    }
} catch {
    if ($movedNew) { Move-Item -LiteralPath $target -Destination $staging }
    if ($movedOld) { Move-Item -LiteralPath $backup -Destination $target }
    Restore-Registration $states
    Write-InstallLog 'Rollback: previous files restored; see registration warnings if any.'
    throw
} finally {
    Remove-OwnedDirectory $staging
}
if ($movedOld) { Remove-OwnedDirectory $backup }
