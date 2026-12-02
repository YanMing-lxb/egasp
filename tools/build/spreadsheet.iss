[Setup]
AppId=EGASP.Spreadsheet
AppName=EGASP Spreadsheet
AppVersion={#EGASPVersion}
DefaultDirName={localappdata}\Programs\EGASP\Spreadsheet
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputBaseFilename=egasp-spreadsheet-{#EGASPVersion}-windows-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "{#Payload}\*"; DestDir: "{tmp}\egasp-payload"; Excludes: "build\*,__pycache__\*,*.pyc"; Flags: recursesubdirs deleteafterinstall
Source: "spreadsheet_install.ps1"; DestDir: "{app}"; Flags: ignoreversion

[Code]
var
  PayloadFailed: Boolean;

procedure ApplyPayload(Action: String);
var
  ResultCode: Integer;
  Args, ReportPath: String;
  Report: AnsiString;
  Started: Boolean;
begin
  ReportPath := ExpandConstant('{tmp}\egasp-install-result.log');
  Args := '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' +
    ExpandConstant('{app}\spreadsheet_install.ps1') + '" -Action ' + Action +
    ' -AppDirectory "' + ExpandConstant('{app}') + '" -LogFile "' + ReportPath + '"';
  if Action = 'Install' then
    Args := Args + ' -Payload "' + ExpandConstant('{tmp}\egasp-payload') + '"';
  Started := Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'), Args,
    '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  if LoadStringFromFile(ReportPath, Report) then
    Log(String(Report));
  if (not Started) or (ResultCode <> 0) then begin
    PayloadFailed := True;
    RaiseException('EGASP ' + Action + ' failed. Close Excel and WPS Spreadsheet and check that the host supports x64 VBA add-ins.');
  end;
end;

function GetCustomSetupExitCode(): Integer;
begin
  Result := 0;
  if PayloadFailed then
    Result := 1;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    ApplyPayload('Install');
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
    ApplyPayload('Uninstall');
end;
