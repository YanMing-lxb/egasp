param(
    [Parameter(Mandatory)][string]$Installer,
    [Parameter(Mandatory)][ValidateSet('excel-only','wps-only','both','cli-only')][string]$Profile,
    [Parameter(Mandatory)][string]$Output,
    [switch]$SelectionMatrix,
    [switch]$ExcelRegistrationReuse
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
$guide = Join-Path $root 'EGASP-First-Run.txt'
$guideLink = Join-Path ([Environment]::GetFolderPath('Programs')) 'EGASP - Setup Guide.lnk'
$uninstaller = Join-Path $root 'unins000.exe'
$cli = Join-Path $root 'addin\egasp.exe'
$cliDirectory = Split-Path -Path $cli
$uninstallKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\EGASP.Spreadsheet_is1'
$initialPath = [Environment]::GetEnvironmentVariable('Path', 'User')
$expected = @{
    'excel-only' = @('Excel.Application')
    'wps-only' = @('ket.Application')
    both = @('Excel.Application', 'ket.Application')
    'cli-only' = @()
}

function Invoke-Setup($binary, $step, $arguments, [int]$expectedExit = 0) {
    $log = Join-Path $out "$step.log"
    $options = "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG=`"$log`" $arguments"
    $process = Start-Process -FilePath $binary -ArgumentList $options -Wait -PassThru -WindowStyle Hidden
    if ($process.ExitCode -ne $expectedExit) { throw "$step exited $($process.ExitCode); expected $expectedExit. See $log" }
}

function Test-SetupGuidance([string]$step, [string]$language, [bool]$excel, [bool]$wps, [bool]$path) {
    $phrases = if ($language -eq 'en') {
        @('Excel: restart Excel', 'WPS: use a VBA-capable x64 edition', 'If macros are blocked',
          'Open a new terminal and run egasp --version', 'You can open EGASP from the Start menu')
    } else {
        @('Excel：重新启动后验证公式', 'WPS：需要支持 VBA 的 x64 版本', '若宏被拦截',
          '请打开新终端，运行 egasp --version', '可从开始菜单打开 EGASP')
    }
    $wanted = @($excel, $wps, ($excel -or $wps), $path, (-not $path))
    $lines = @(Select-String -LiteralPath (Join-Path $out "$step.log") -SimpleMatch 'EGASP-GUIDANCE:' -Encoding UTF8)
    for ($i = 0; $i -lt $phrases.Count; $i++) {
        $found = [bool]($lines | Where-Object { $_.Line.Contains($phrases[$i]) } | Select-Object -First 1)
        if ($found -ne $wanted[$i]) { throw "Unexpected setup guidance in ${step}: $($phrases[$i])" }
    }
}

function Test-InstalledCli($version, [bool]$withPath = $true) {
    if (-not (Test-Path -LiteralPath $guideLink -PathType Leaf)) { throw 'Start menu setup guide link is missing.' }
    if (-not (Test-Path -LiteralPath (Join-Path $cliDirectory 'EGASP-Spreadsheet-Help.html') -PathType Leaf)) {
        throw 'Installed spreadsheet help is missing.'
    }
    $text = Get-Content -LiteralPath $guide -Raw -Encoding UTF8
    foreach ($step in @('VBA', 'Tools > Add-ins', 'Excel Add-ins > Go', '#NAME?', 'egasp --version')) {
        if (-not $text.Contains($step)) { throw "Installed setup guide is missing: $step" }
    }
    $entry = Get-ItemProperty -LiteralPath $uninstallKey
    if ($entry.DisplayName -ne 'EGASP' -or $entry.DisplayIcon -ne $cli) { throw 'Installed product name or icon mismatch.' }
    $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
    if (@(($userPath -split ';') | Where-Object { $_ -eq $cliDirectory }).Count -ne [int]$withPath) {
        throw 'User PATH does not match the selected CLI option.'
    }
    $processPath = $env:Path
    try {
        if ($withPath) {
            $env:Path = "$userPath;$processPath"
            $installed = Get-Command egasp.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1
            if ($installed.Source -ne $cli) { throw 'egasp.exe did not resolve to this installation.' }
        }
        if ((& $cli --version) -ne "egasp $version" -or $LASTEXITCODE) { throw 'CLI version check failed.' }
        $json = & $cli --format json 25
        if ($LASTEXITCODE -or -not ($json | ConvertFrom-Json)) { throw 'CLI JSON query failed.' }
        $phaseInvalid = (& $cli --format json -qv 0 101) | ConvertFrom-Json
        if ($LASTEXITCODE -or $null -ne $phaseInvalid.results[0].rho) {
            throw 'CLI phase-invalid cell must serialize as JSON null.'
        }
    } finally {
        $env:Path = $processPath
    }
}

try {
    $target = "/DIR=`"$root`""
    Invoke-Setup $setup 'install' "$target /LANG=english"
    $actual = Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
    if (($actual.hosts -join ',') -ne ($expected[$Profile] -join ',')) {
        throw "Detected host set does not match $Profile"
    }
    Test-SetupGuidance 'install' 'en' $true $true $true
    Test-InstalledCli $actual.version
    Set-Content -LiteralPath $userFile -Value 'preserve this file'
    Invoke-Setup $setup 'upgrade' "$target /LANG=chinesesimplified"
    Test-SetupGuidance 'upgrade' 'zh' $true $true $true
    Test-InstalledCli $actual.version
    if ((Get-Content -LiteralPath $userFile) -ne 'preserve this file') { throw 'Upgrade changed user data.' }
    if ($ExcelRegistrationReuse) {
        if ($Profile -notin @('excel-only', 'both')) { throw 'Excel registration reuse requires Excel.' }
        if (-not (Select-String -LiteralPath (Join-Path $out 'upgrade.log') -Pattern 'TIMING reuse-Excel.Application=' -Quiet)) {
            throw 'Upgrade did not reuse the confirmed Excel startup entry.'
        }
        $addin = Join-Path $root 'addin\EGASP.xlam'
        $matching = @(foreach ($options in Get-Item -Path 'HKCU:\Software\Microsoft\Office\*\Excel\Options') {
            foreach ($name in $options.GetValueNames()) {
                if ($name -match '^OPEN\d*$' -and
                    ([string]$options.GetValue($name) -replace '^\s*/R\s+', '').Trim().Trim('"') -eq $addin) {
                    @{ key = $options.PSPath; name = $name; value = $options.GetValue($name); kind = $options.GetValueKind($name) }
                }
            }
        })
        if ($matching.Count -ne 1) { throw 'Could not identify exactly one owned Microsoft Excel startup entry.' }
        $startup = $matching[0]
        Remove-ItemProperty -LiteralPath $startup.key -Name $startup.name
        try {
            Invoke-Setup $setup 'repair-excel' $target
            if (-not (Select-String -LiteralPath (Join-Path $out 'repair-excel.log') -Pattern 'TIMING register-Excel.Application=' -Quiet)) {
                throw 'Upgrade did not repair a missing Excel startup entry through COM.'
            }
        } catch {
            New-ItemProperty -LiteralPath $startup.key -Name $startup.name -Value $startup.value -PropertyType $startup.kind -Force | Out-Null
            throw
        }
    }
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
    if ($SelectionMatrix) {
        if ($Profile -ne 'both') { throw 'Use -SelectionMatrix on a machine with both Office hosts.' }
        foreach ($selection in @(
            @{ tasks = 'excel,clipath'; hosts = 'Excel.Application'; path = $true },
            @{ tasks = 'wps'; hosts = 'ket.Application'; path = $false },
            @{ tasks = 'clipath'; hosts = ''; path = $true }
        )) {
            $unrelatedExcel = $null
            $excelProcess = $null
            try {
                if ($selection.tasks -eq 'clipath') {
                    $unrelatedExcel = New-Object -ComObject Excel.Application
                    $null = $unrelatedExcel.Version
                    $excelProcess = Get-Process EXCEL | Select-Object -First 1
                }
                $step = 'tasks-' + $selection.tasks
                Invoke-Setup $setup $step "$target /LANG=english /TASKS=$($selection.tasks)"
                Test-SetupGuidance $step 'en' ($selection.hosts -eq 'Excel.Application') ($selection.hosts -eq 'ket.Application') $selection.path
                if ($null -ne $excelProcess -and $excelProcess.HasExited) {
                    throw 'CLI-only setup closed the unrelated Excel instance.'
                }
            } finally {
                if ($null -ne $unrelatedExcel) {
                    $unrelatedExcel.Quit()
                    $null = [Runtime.InteropServices.Marshal]::FinalReleaseComObject($unrelatedExcel)
                }
                if ($null -ne $excelProcess -and -not $excelProcess.WaitForExit(10000)) {
                    throw 'The acceptance Excel instance did not exit.'
                }
            }
            $actual = Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
            if (($actual.hosts -join ',') -ne $selection.hosts) { throw "Wrong hosts for $($selection.tasks)" }
            Test-InstalledCli $actual.version $selection.path
            $addin = Join-Path $root 'addin\EGASP.xlam'
            $wps = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Software\Kingsoft\Office\6.0\et\LoadMacros')
            $registration = if ($null -ne $wps) {
                try { $wps.GetValue($addin) } finally { $wps.Dispose() }
            }
            if (($registration -eq '1') -ne ($selection.hosts -eq 'ket.Application')) {
                throw "WPS registration does not match $($selection.tasks)"
            }
        }
    }
    $pythonRuntime = @(Get-ChildItem -LiteralPath (Join-Path $root 'addin') -Filter 'python*.dll' -File -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '^python(\d)(\d+)\.dll$' })
    if ($pythonRuntime.Count -ne 1) {
        throw 'Could not identify the installed Python runtime DLL.'
    }
    $runtimeMatch = [regex]::Match($pythonRuntime[0].Name, '^python(\d)(\d+)\.dll$')
    if (-not $runtimeMatch.Success) {
        throw 'Could not identify the installed Python runtime DLL.'
    }
    $pythonTag = $runtimeMatch.Groups[1].Value + $runtimeMatch.Groups[2].Value
    $cache = Join-Path $root "addin\packages\egasp\__pycache__\version.cpython-$pythonTag.opt-2.pyc"
    $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($cache))
    Set-Content -LiteralPath $cache -Value 'bytecode cache fixture'
    Invoke-Setup $uninstaller 'uninstall' ''
    if ((Test-Path -LiteralPath $guide) -or (Test-Path -LiteralPath $guideLink)) {
        throw 'Uninstall did not remove the installed guide and its shortcut.'
    }
    $remaining = @(Get-ChildItem -LiteralPath $root -File -Force -Recurse | Select-Object -ExpandProperty FullName)
    if ($remaining.Count -ne 1 -or $remaining[0] -ne $userFile -or
        (Get-Content -LiteralPath $userFile) -ne 'preserve this file') {
        throw 'Uninstall did not preserve only user data.'
    }
    if ((Test-Path -LiteralPath $cli) -or ([Environment]::GetEnvironmentVariable('Path', 'User') -ne $initialPath)) {
        throw 'Uninstall did not remove the CLI and restore user PATH.'
    }
    Invoke-Setup $setup 'reinstall' "$target /LANG=english /TASKS=excel,wps,clipath"
    Test-InstalledCli $actual.version
    if (-not (Test-Path -LiteralPath $manifest)) { throw 'Reinstall did not restore the add-in.' }
    Remove-Item -LiteralPath $userFile
    Invoke-Setup $uninstaller 'uninstall-clean' ''
    if (Test-Path -LiteralPath $root) { throw 'Uninstall left the installation directory behind.' }
    $installerLogs = @(Get-ChildItem -LiteralPath (Join-Path $env:LOCALAPPDATA 'EGASP\Logs') -File -Force -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '^spreadsheet-(Install|Uninstall)-\d{8}-\d{6}\.log$' })
    if ($installerLogs.Count -gt 0) { throw 'Uninstall left EGASP installer logs behind.' }
    Write-Output "Install, upgrade, uninstall and reinstall passed for $Profile."
} finally {
    if (Test-Path -LiteralPath $uninstaller) { Invoke-Setup $uninstaller 'cleanup' '' }
}
