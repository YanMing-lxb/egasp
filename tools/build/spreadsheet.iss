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
  InstallSummary: String;

procedure ApplyPayload(Action: String);
var
  ResultCode, I: Integer;
  Args, ReportPath: String;
  Report: TArrayOfString;
  Started: Boolean;
begin
  ReportPath := ExpandConstant('{localappdata}\EGASP\Logs\spreadsheet-') + Action + '-' +
    GetDateTimeString('yyyymmdd-hhnnss', '-', ':') + '.log';
  Args := '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' +
    ExpandConstant('{app}\spreadsheet_install.ps1') + '" -Action ' + Action +
    ' -AppDirectory "' + ExpandConstant('{app}') + '" -LogFile "' + ReportPath + '"';
  if Action = 'Install' then
    Args := Args + ' -Version "{#EGASPVersion}" -Payload "' + ExpandConstant('{tmp}\egasp-payload') + '"';
  Started := Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'), Args,
    '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  if LoadStringsFromFile(ReportPath, Report) then begin
    InstallSummary := '';
    for I := 0 to GetArrayLength(Report) - 1 do
      InstallSummary := InstallSummary + Report[I] + #13#10;
    Log(InstallSummary);
  end;
  if (not Started) or (ResultCode <> 0) then begin
    PayloadFailed := True;
    RaiseException('EGASP ' + Action + ' failed.' + #13#10 + InstallSummary + #13#10 + 'Log: ' + ReportPath);
  end;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if (CurPageID = wpFinished) and not PayloadFailed then begin
    WizardForm.FinishedLabel.Height := ScaleY(145);
    WizardForm.FinishedLabel.Caption := InstallSummary + #13#10 +
      'Restart Excel or WPS, then enter =EG_RHO("volume",50%,25) in a cell.' + #13#10 +
      'Expected result: 1071.11 kg/m3. Use EGASP > Diagnostics if the formula fails.';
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
