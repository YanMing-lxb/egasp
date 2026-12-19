"""安装脚本在 Excel 缺失时仍能清理遗留启动注册项。"""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

if sys.platform == "win32":
    import winreg

SCRIPT = Path(__file__).resolve().parents[2] / "tools" / "build" / "spreadsheet_install.ps1"
ADDIN = r"C:\Program Files\EGASP\addin\EGASP.xlam"
OTHER_ADDIN = r"C:\Other\EGASP\addin\EGASP.xlam"

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows 注册表测试")


def _delete_tree(path: str) -> None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
            while True:
                try:
                    child = winreg.EnumKey(key, 0)
                except OSError:
                    break
                _delete_tree(path + "\\" + child)
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
    except FileNotFoundError:
        pass


def _set_value(path: str, name: str, value: str | int, value_type: int) -> None:
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_WRITE) as key:
        winreg.SetValueEx(key, name, 0, value_type, value)


def _value_exists(path: str, name: str) -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            winreg.QueryValueEx(key, name)
            return True
    except FileNotFoundError:
        return False


def test_remove_excel_startup_registration_without_com() -> None:
    shell = shutil.which("powershell") or shutil.which("pwsh")
    if shell is None:
        pytest.skip("缺少 PowerShell")

    base = rf"Software\EGASP-Installer-Test-{uuid.uuid4().hex}"
    office = base + r"\Office"
    options16 = office + r"\16.0\Excel\Options"
    manager16 = office + r"\16.0\Excel\Add-in Manager"
    options15 = office + r"\15.0\Excel\Options"
    try:
        _set_value(options16, "OPEN", f'/R "{ADDIN}"', winreg.REG_SZ)
        _set_value(options16, "OPEN1", '"C:\\Program Files (x86)\\REFPROP\\REFPROP.XLA"', winreg.REG_SZ)
        _set_value(options16, "OPEN2", f'"{ADDIN}"', winreg.REG_SZ)
        _set_value(options16, "OPEN3", 1, winreg.REG_DWORD)
        _set_value(options16, "OPEN4", f'/R "{OTHER_ADDIN}"', winreg.REG_SZ)
        _set_value(manager16, ADDIN, "", winreg.REG_SZ)
        _set_value(manager16, OTHER_ADDIN, "", winreg.REG_SZ)
        _set_value(options15, "OPEN", f'/R "{ADDIN}"', winreg.REG_SZ)
        _set_value(options15, "OPEN1", f'/R "{OTHER_ADDIN}"', winreg.REG_SZ)

        script = r"""
$ErrorActionPreference = 'Stop'
$tokens = $null
$errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    $env:EGASP_INSTALL_SCRIPT, [ref]$tokens, [ref]$errors
)
if ($errors.Count -gt 0) { throw ($errors | Out-String) }
$function = $ast.Find({
    param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
        $node.Name -eq 'Remove-ExcelStartupRegistration'
}, $true)
if ($null -eq $function) { throw 'Remove-ExcelStartupRegistration not found' }
Invoke-Expression $function.Extent.Text
$root = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey($env:EGASP_TEST_OFFICE_KEY, $true)
if ($null -eq $root) { throw 'test registry key missing' }
try { $removed = Remove-ExcelStartupRegistration $root $env:EGASP_TEST_ADDIN }
finally { $root.Dispose() }
Write-Output "REMOVED=$removed"
"""
        env = os.environ.copy()
        env["EGASP_INSTALL_SCRIPT"] = str(SCRIPT)
        env["EGASP_TEST_OFFICE_KEY"] = office
        env["EGASP_TEST_ADDIN"] = ADDIN
        encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        completed = subprocess.run(
            [shell, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
            capture_output=True,
            text=True,
            timeout=30,
            env=env,
            check=False,
        )
        assert completed.returncode == 0, completed.stderr
        assert "REMOVED=4" in completed.stdout

        assert not _value_exists(options16, "OPEN")
        assert not _value_exists(options16, "OPEN2")
        assert not _value_exists(manager16, ADDIN)
        assert not _value_exists(options15, "OPEN")
        assert _value_exists(options16, "OPEN1")
        assert _value_exists(options16, "OPEN3")
        assert _value_exists(options16, "OPEN4")
        assert _value_exists(manager16, OTHER_ADDIN)
        assert _value_exists(options15, "OPEN1")
    finally:
        _delete_tree(base)


def test_set_excel_startup_registration_without_com() -> None:
    shell = shutil.which("powershell") or shutil.which("pwsh")
    if shell is None:
        pytest.skip("缺少 PowerShell")

    base = rf"Software\EGASP-Installer-Test-{uuid.uuid4().hex}"
    office = base + r"\Office"
    options16 = office + r"\16.0\Excel\Options"
    try:
        _set_value(options16, "OPEN", '"C:\\Program Files (x86)\\REFPROP\\REFPROP.XLA"', winreg.REG_SZ)

        script = r"""
$ErrorActionPreference = 'Stop'
$tokens = $null
$errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    $env:EGASP_INSTALL_SCRIPT, [ref]$tokens, [ref]$errors
)
if ($errors.Count -gt 0) { throw ($errors | Out-String) }
$function = $ast.Find({
    param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
        $node.Name -eq 'Set-ExcelStartupRegistration'
}, $true)
if ($null -eq $function) { throw 'Set-ExcelStartupRegistration not found' }
Invoke-Expression $function.Extent.Text
$root = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey($env:EGASP_TEST_OFFICE_KEY, $true)
if ($null -eq $root) { throw 'test registry key missing' }
try {
    $first = Set-ExcelStartupRegistration $root '16.0' $env:EGASP_TEST_ADDIN $true
    $second = Set-ExcelStartupRegistration $root '16.0' $env:EGASP_TEST_ADDIN $true
    $off = Set-ExcelStartupRegistration $root '16.0' $env:EGASP_TEST_ADDIN $false
    $offAgain = Set-ExcelStartupRegistration $root '16.0' $env:EGASP_TEST_ADDIN $false
} finally { $root.Dispose() }
Write-Output "RESULTS=$first,$second,$off,$offAgain"
"""
        env = os.environ.copy()
        env["EGASP_INSTALL_SCRIPT"] = str(SCRIPT)
        env["EGASP_TEST_OFFICE_KEY"] = office
        env["EGASP_TEST_ADDIN"] = ADDIN
        encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        completed = subprocess.run(
            [shell, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
            capture_output=True,
            text=True,
            timeout=30,
            env=env,
            check=False,
        )
        assert completed.returncode == 0, completed.stderr
        assert "RESULTS=False,True,True,False" in completed.stdout

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, options16) as key:
            assert winreg.QueryValueEx(key, "OPEN")[0] == '"C:\\Program Files (x86)\\REFPROP\\REFPROP.XLA"'
            assert not _value_exists(options16, "OPEN1")
    finally:
        _delete_tree(base)
