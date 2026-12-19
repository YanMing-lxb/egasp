param(
    [Parameter(Mandatory)][ValidateSet('Install', 'Uninstall')][string]$Action,
    [Parameter(Mandatory)][string]$AppDirectory,
    [string]$Payload,
    [string]$Version,
    [string]$LogFile,
    [ValidateSet('both', 'excel', 'wps', 'none')][string]$HostSelection = 'both',
    [ValidateSet('yes', 'no')][string]$CliPath = 'yes'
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
$phaseTimer = [Diagnostics.Stopwatch]::StartNew()
function Write-Phase([string]$phase) {
    Write-InstallLog ("TIMING {0}={1} ms" -f $phase, $phaseTimer.ElapsedMilliseconds)
    $phaseTimer.Restart()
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

function Get-UserPath {
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment')
    if ($null -eq $key) { return @{ Exists = $false } }
    try {
        if ($key.GetValueNames() -notcontains 'Path') { return @{ Exists = $false } }
        $kind = $key.GetValueKind('Path')
        if ($kind -notin @('String', 'ExpandString')) { throw 'The current user PATH is not a registry string.' }
        return @{
            Exists = $true
            Value = $key.GetValue('Path', '', [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
            Kind = $kind
        }
    } finally {
        $key.Dispose()
    }
}

function Write-UserPath($state) {
    $key = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('Environment')
    try {
        if ($state.Exists) { $key.SetValue('Path', $state.Value, $state.Kind) }
        else { $key.DeleteValue('Path', $false) }
    } finally {
        $key.Dispose()
    }
}

function Find-CliPath($entries) {
    for ($i = 0; $i -lt $entries.Count; $i++) {
        $entry = [Environment]::ExpandEnvironmentVariables($entries[$i].Trim().Trim('"')).TrimEnd([char]'\')
        if ($entry -eq $target.TrimEnd([char]'\')) { return $i }
    }
    return -1
}

function Get-RegistryDefault([Microsoft.Win32.RegistryKey]$root, [string]$path) {
    $key = $root.OpenSubKey($path)
    if ($null -eq $key) { return }
    try { $key.GetValue('') } finally { $key.Dispose() }
}

function Get-ComExecutable([string]$id, [Microsoft.Win32.RegistryView]$view) {
    $root = [Microsoft.Win32.RegistryKey]::OpenBaseKey('ClassesRoot', $view)
    try {
        $class = Get-RegistryDefault $root "$id\CLSID"
        if (-not $class) { return }
        $command = Get-RegistryDefault $root "CLSID\$class\LocalServer32"
        if ($command -match '^\s*"([^"]+)"|^\s*(.+?\.exe)(?:\s|$)') {
            if ($Matches[1]) { $Matches[1] } else { $Matches[2] }
        }
    } finally { $root.Dispose() }
}

function Get-ExecutableMachine([string]$executable) {
    try {
        $reader = [IO.BinaryReader]::new([IO.File]::OpenRead($executable))
        try {
            if ($reader.ReadUInt16() -ne 0x5A4D) { return }
            $reader.BaseStream.Position = 60
            $reader.BaseStream.Position = $reader.ReadInt32()
            if ($reader.ReadUInt32() -eq 0x4550) { $reader.ReadUInt16() }
        } finally { $reader.Dispose() }
    } catch {
        Write-InstallLog "Could not inspect registered executable '$executable' ($($_.Exception.Message))."
    }
}

function Test-WpsExecutable([string]$executable) {
    if (-not $executable) { return $false }
    $name = [IO.Path]::GetFileName($executable.Trim().Trim('"'))
    return $name -match '^(et|wps|ksolaunch)\.exe$'
}

function Get-AppPathsExecutable([string]$exeName) {
    $appPath = "SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\$exeName"
    foreach ($root in [Microsoft.Win32.Registry]::CurrentUser, [Microsoft.Win32.Registry]::LocalMachine) {
        $path = Get-RegistryDefault $root $appPath
        if (-not $path) { continue }
        $clean = $path.Trim().Trim('"')
        if (Test-WpsExecutable $clean) { continue }
        if (Test-Path -LiteralPath $clean -PathType Leaf) { return $clean }
    }
}

function Get-SpreadsheetApplications {
    foreach ($id in 'Excel.Application', 'ket.Application') {
        $exeName = if ($id -eq 'ket.Application') { 'et.exe' } else { 'excel.exe' }
        $native = Get-ComExecutable $id Registry64
        $directRegistry = $false
        if ($id -eq 'Excel.Application' -and (Test-WpsExecutable $native)) {
            # WPS 接管 Excel.Application 时改从 App Paths 定位真正的 Excel，直接写启动项注册。
            $native = Get-AppPathsExecutable $exeName
            $directRegistry = [bool]$native
        }
        $nativeMachine = if ($native) { Get-ExecutableMachine $native }
        $officeVersion = if ($nativeMachine -eq 0x8664) {
            $info = [Diagnostics.FileVersionInfo]::GetVersionInfo($native)
            "$($info.ProductMajorPart).$($info.ProductMinorPart)"
        }

        $wow = if ($directRegistry) { $null } else { Get-ComExecutable $id Registry32 }
        $wowMachine = if ($wow -and $wow -ne $native) { Get-ExecutableMachine $wow }
        $has32Bit = $nativeMachine -in @(0x014C, 0x01C4) -or $wowMachine -in @(0x014C, 0x01C4)
        if (-not ($nativeMachine -or $wowMachine)) {
            # 无 VBA 的宿主也可能通过 App Paths 登记启动程序。
            $path = Get-AppPathsExecutable $exeName
            if ($path) {
                $machine = Get-ExecutableMachine $path
                if ($machine) { $has32Bit = $machine -in @(0x014C, 0x01C4) }
            }
        }
        [pscustomobject]@{ Id = $id; OfficeVersion = $officeVersion; Has32Bit = $has32Bit; DirectRegistry = $directRegistry }
    }
}

function Test-ExcelStartupRegistration([string]$officeVersion) {
    $base = "Software\Microsoft\Office\$officeVersion\Excel"
    $disabled = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey("$base\Resiliency\DisabledItems")
    if ($null -ne $disabled) {
        try {
            if ($disabled.ValueCount -gt 0) { return $false }
        } finally { $disabled.Dispose() }
    }
    $options = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey("$base\Options")
    if ($null -eq $options) { return $false }
    try {
        $matchesAddin = 0
        foreach ($name in $options.GetValueNames()) {
            if ($name -notmatch '^OPEN\d*$') { continue }
            $value = $options.GetValue($name)
            if ($value -isnot [string] -or $value -notmatch 'EGASP\.xlam"?\s*$') { continue }
            $path = ($value -replace '^\s*/R\s+', '').Trim().Trim('"')
            if ($path -ne $addin) { return $false }
            $matchesAddin++
        }
        return $matchesAddin -eq 1
    } finally {
        $options.Dispose()
    }
}

function Remove-ExcelStartupRegistration([Microsoft.Win32.RegistryKey]$officeRoot, [string]$addin) {
    $removed = 0
    foreach ($version in $officeRoot.GetSubKeyNames()) {
        $excel = "$version\Excel"
        $options = $officeRoot.OpenSubKey("$excel\Options", $true)
        if ($null -ne $options) {
            try {
                foreach ($name in $options.GetValueNames()) {
                    if ($name -notmatch '^OPEN\d*$') { continue }
                    $value = $options.GetValue(
                        $name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames
                    )
                    if ($value -isnot [string]) { continue }
                    $path = ($value -replace '^\s*/R\s+', '').Trim().Trim('"')
                    if ($path -ne $addin) { continue }
                    $options.DeleteValue($name, $false)
                    $removed++
                }
            } finally { $options.Dispose() }
        }
        $manager = $officeRoot.OpenSubKey("$excel\Add-in Manager", $true)
        if ($null -ne $manager) {
            try {
                foreach ($name in $manager.GetValueNames()) {
                    if ($name.Trim().Trim('"') -ne $addin) { continue }
                    $manager.DeleteValue($name, $false)
                    $removed++
                }
            } finally { $manager.Dispose() }
        }
    }
    return $removed
}

function Set-ExcelStartupRegistration([Microsoft.Win32.RegistryKey]$officeRoot, [string]$officeVersion, [string]$addin, [bool]$enabled) {
    $optionsPath = "$officeVersion\Excel\Options"
    $key = $officeRoot.OpenSubKey($optionsPath, $true)
    if ($null -eq $key -and $enabled) { $key = $officeRoot.CreateSubKey($optionsPath) }
    if ($null -eq $key) { return $false }
    try {
        $matchName = $null
        foreach ($name in $key.GetValueNames()) {
            if ($name -notmatch '^OPEN\d*$') { continue }
            $value = $key.GetValue($name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
            if ($value -isnot [string]) { continue }
            $path = ($value -replace '^\s*/R\s+', '').Trim().Trim('"')
            if ($path -ne $addin) { continue }
            $matchName = $name
            break
        }
        $before = ($null -ne $matchName)
        if ($enabled) {
            if ($null -eq $matchName) {
                $names = @($key.GetValueNames())
                $index = 0
                while ($true) {
                    $candidate = if ($index -eq 0) { 'OPEN' } else { "OPEN$index" }
                    if ($names -notcontains $candidate) { $matchName = $candidate; break }
                    $index++
                }
            }
            $key.SetValue($matchName, '/R "' + $addin + '"', [Microsoft.Win32.RegistryValueKind]::String)
        } elseif ($null -ne $matchName) {
            $key.DeleteValue($matchName, $false)
        }
        return $before
    } finally { $key.Dispose() }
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
    if ($id -eq 'Excel.Application' -and (Test-WpsExecutable (Get-ComExecutable $id Registry64))) {
        # Excel.Application 被 WPS 接管时不能走 COM，否则注册到的是 WPS 表格。
        $executable = Get-AppPathsExecutable 'excel.exe'
        if (-not $executable) {
            if ($enabled) { throw 'Microsoft Excel was not found; Excel.Application is handled by WPS.' }
            return $false
        }
        $info = [Diagnostics.FileVersionInfo]::GetVersionInfo($executable)
        $officeVersion = "$($info.ProductMajorPart).$($info.ProductMinorPart)"
        if (-not $officeVersion -or $officeVersion -eq '0.0') { throw 'Cannot determine the Microsoft Excel version.' }
        $officeRoot = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Software\Microsoft\Office', $true)
        if ($null -eq $officeRoot -and $enabled) {
            $officeRoot = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('Software\Microsoft\Office')
        }
        if ($null -eq $officeRoot) { return $false }
        try {
            return Set-ExcelStartupRegistration $officeRoot $officeVersion $addin ([bool]$enabled)
        } finally { $officeRoot.Dispose() }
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
        # 内置 Python 可能为清单中的模块生成字节码，这些缓存不属于用户文件。
        if ($relative -match '^packages\\(?<directory>.*\\)?__pycache__\\(?<module>[^\\]+)\.cpython-\d+(?:\.opt-[12])?\.pyc$') {
            $source = "packages\$($Matches.directory)$($Matches.module).py"
            if ($inventory.files -contains $source) { continue }
        }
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

$detected = @(Get-SpreadsheetApplications)
$applications = @($detected | Where-Object OfficeVersion)
$ids = @($applications | ForEach-Object { $_.Id })
Write-InstallLog "PowerShell x64=$([Environment]::Is64BitProcess); hosts=$($ids -join ', ')"
if ($Action -eq 'Install') {
    $hosts32Bit = @($detected | Where-Object Has32Bit | ForEach-Object { $_.Id })
    Write-InstallLog "EGASP-32BIT-HOSTS:$($hosts32Bit -join ',')"
}
$requested = @(
    if ($HostSelection -in @('both', 'excel')) { 'Excel.Application' }
    if ($HostSelection -in @('both', 'wps')) { 'ket.Application' }
)
$selected = @($ids | Where-Object { $Action -eq 'Install' -and $requested -contains $_ })
Write-Phase 'detect-hosts'
$states = [ordered]@{}
$installing = $Action -eq 'Install'
$stagedFiles = @()
if ($installing) {
    if ($Version -notmatch '^\d+\.\d+\.\d+$') { throw 'Missing package version.' }
    foreach ($name in 'egasp.exe', 'EGASP.xlam', 'egasp_bridge.dll', 'EGASP-Spreadsheet-Help.html', $ownership) {
        if (-not (Test-Path -LiteralPath (Join-Path $Payload $name) -PathType Leaf)) {
            throw "Incomplete installation payload: $name"
        }
    }
    $runtimeDlls = @(Get-ChildItem -LiteralPath $Payload -Filter 'python*.dll' -File |
        Where-Object { $_.Name -match '^python(\d)(\d+)\.dll$' })
    if ($runtimeDlls.Count -ne 1) {
        throw 'Incomplete installation payload: private Python runtime DLL'
    }
    $Payload = (Get-Item -LiteralPath $Payload).FullName
    $stagedFiles = @(Get-TreeFiles $Payload | ForEach-Object { $_.Substring($Payload.Length + 1) })
    if ($stagedFiles -contains $inventoryName) { throw 'Package contains a reserved inventory name.' }
}
$inventory = @{ files = @(); hosts = @(); ownsCliPath = $false }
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
    } elseif (Test-Path -LiteralPath (Join-Path $target $ownership) -PathType Leaf) {
        throw 'The existing EGASP installation has no inventory.'
    } elseif (-not $installing) {
        exit 0
    }
} elseif (-not $installing) {
    exit 0
}
$hostProcesses = @(
    if ($selected -contains 'Excel.Application' -or $inventory.hosts -contains 'Excel.Application') {
        @{ Name = 'EXCEL'; Label = 'Microsoft Excel' }
    }
    if ($selected -contains 'ket.Application' -or $inventory.hosts -contains 'ket.Application') {
        @{ Name = 'et'; Label = 'WPS Spreadsheet' }
    }
)
foreach ($hostProcess in $hostProcesses) {
    foreach ($process in (Get-Process -Name $hostProcess.Name -ErrorAction SilentlyContinue)) {
        # Excel COM 的 Quit 返回后，后台进程可能还要数秒才能释放文件。
        if ($process.MainWindowHandle -ne 0 -or -not $process.WaitForExit(5000)) {
            throw "Save your work and close $($hostProcess.Label) before applying the EGASP add-in changes."
        }
    }
}
$keepExcelRegistration = $false
if ($installing -and $selected -contains 'Excel.Application' -and $inventory.hosts -contains 'Excel.Application' -and
    (Test-Path -LiteralPath $addin -PathType Leaf)) {
    $excel = $applications | Where-Object { $_.Id -eq 'Excel.Application' } | Select-Object -First 1
    $keepExcelRegistration = Test-ExcelStartupRegistration $excel.OfficeVersion
}
$pathBefore = Get-UserPath
$pathChanged = $false
$pathOwned = [bool]$inventory.ownsCliPath
$entries = [Collections.Generic.List[string]]::new()
if ($pathBefore.Value) { $entries.AddRange([string[]]($pathBefore.Value -split ';')) }
$pathIndex = Find-CliPath $entries
$staging = Join-Path $app ('egasp-stage-' + [guid]::NewGuid())
$backup = Join-Path $app ('egasp-backup-' + [guid]::NewGuid())
$movedOld = $false
$movedNew = $false
try {
    $null = [IO.Directory]::CreateDirectory($staging)
    if ($installing) {
        Get-ChildItem -LiteralPath $Payload -Force | Copy-Item -Destination $staging -Recurse -Force
    }
    Write-Phase 'stage-files'
    foreach ($id in $inventory.hosts) {
        if (-not $installing -or $selected -notcontains $id) {
            if ($id -eq 'ket.Application' -or $ids -contains $id) {
                $states[$id] = Set-Addin $id $false
                Write-Phase "unregister-$id"
            } elseif ($id -eq 'Excel.Application') {
                $office = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Software\Microsoft\Office', $true)
                if ($null -ne $office) {
                    try { $removed = Remove-ExcelStartupRegistration $office $addin }
                    finally { $office.Dispose() }
                    Write-InstallLog "Microsoft Excel (unavailable): removed $removed stale registration value(s)."
                    Write-Phase 'unregister-Excel.Application'
                }
            }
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
    Write-Phase 'swap-files'
    if ($installing) {
        foreach ($id in $selected) {
            if ($id -eq 'Excel.Application' -and $keepExcelRegistration) {
                Write-InstallLog 'Microsoft Excel (x64): kept the existing EGASP startup registration.'
                Write-Phase 'reuse-Excel.Application'
                continue
            }
            $states[$id] = Set-Addin $id $true
            $label = if ($id -eq 'ket.Application') { 'WPS Spreadsheet' } else { 'Microsoft Excel' }
            Write-InstallLog "$label (x64): registered; restart to load EGASP."
            Write-Phase "register-$id"
        }
        if ($CliPath -eq 'yes' -and $pathIndex -lt 0) {
            $entries.Insert(0, $target)
            $pathOwned = $true
            $pathChanged = $true
        }
    }
    if ((-not $installing -or $CliPath -eq 'no') -and $pathOwned) {
        if ($pathIndex -ge 0) {
            $entries.RemoveAt($pathIndex)
            $pathChanged = $true
        }
        $pathOwned = $false
        $pathIndex = -1
    }
    if ($pathChanged) {
        $kind = if ($pathBefore.Exists) { $pathBefore.Kind } else { [Microsoft.Win32.RegistryValueKind]::ExpandString }
        Write-UserPath @{ Exists = $entries.Count -gt 0; Value = $entries -join ';'; Kind = $kind }
    }
    Write-Phase 'user-path'
    if ($installing) {
        @{ schema = 1; version = $Version; files = $stagedFiles; hosts = $selected
           requestedHosts = $requested; ownsCliPath = $pathOwned } |
            ConvertTo-Json -Depth 3 | Set-Content -LiteralPath (Join-Path $target $inventoryName) -Encoding UTF8
        Write-InstallLog "EGASP-HOSTS:$($selected -join ',')"
        Write-InstallLog "EGASP-AVAILABLE-HOSTS:$($ids -join ',')"
        Write-InstallLog "EGASP-CLI-PATH:$($pathOwned -or $pathIndex -ge 0)"
    }
} catch {
    if ($movedNew) { Move-Item -LiteralPath $target -Destination $staging }
    if ($movedOld) { Move-Item -LiteralPath $backup -Destination $target }
    Restore-Registration $states
    if ($pathChanged) {
        try { Write-UserPath $pathBefore }
        catch { Write-InstallLog "Could not restore user PATH: $_" }
    }
    Write-InstallLog 'Rollback: previous files restored; see registration warnings if any.'
    throw
} finally {
    Remove-OwnedDirectory $staging
}
if ($movedOld) { Remove-OwnedDirectory $backup }
