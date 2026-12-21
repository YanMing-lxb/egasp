[Setup]
AppId=EGASP.Spreadsheet
AppName=EGASP
UninstallDisplayName=EGASP
AppVersion={#EGASPVersion}
AppPublisher={#EGASPPublisher}
AppPublisherURL={#EGASPHomepage}
AppSupportURL={#EGASPSupportURL}
AppUpdatesURL={#EGASPHomepage}/releases
VersionInfoVersion={#EGASPVersion}
VersionInfoDescription=EGASP Installer for Excel, WPS and Windows CLI
VersionInfoProductTextVersion={#EGASPVersion}
UninstallDisplaySize={#EGASPPayloadSize}
DefaultDirName={localappdata}\Programs\EGASP
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputBaseFilename=egasp-{#EGASPVersion}-windows-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=..\..\src\egasp\data\egasp.ico
UninstallDisplayIcon={app}\addin\egasp.exe
ChangesEnvironment=yes
ShowLanguageDialog=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "chinesesimplified"; MessagesFile: "ChineseSimplified.isl"

[CustomMessages]
english.InstallFailed=Could not install EGASP.
chinesesimplified.InstallFailed=EGASP 安装失败。
english.UninstallFailed=Could not uninstall EGASP.
chinesesimplified.UninstallFailed=EGASP 卸载失败。
english.LogPath=Log:
chinesesimplified.LogPath=日志：

english.HostGroup=Spreadsheet integration
chinesesimplified.HostGroup=表格集成
english.ExcelTask=Register the Excel x64 add-in
chinesesimplified.ExcelTask=注册 Excel x64 加载项
english.WpsTask=Register the WPS x64 add-in (requires VBA support)
chinesesimplified.WpsTask=注册 WPS x64 加载项（需要 VBA 支持）
english.CliTask=Add egasp to the current user's PATH
chinesesimplified.CliTask=将 egasp 加入当前用户的 PATH
english.OpenGuide=Open Setup Guide
chinesesimplified.OpenGuide=打开安装后指南
english.FindGuide=To reopen the guide later, press the Windows key, type EGASP - Setup Guide, and select it in the search results.
chinesesimplified.FindGuide=以后要重新查看指南，按 Windows 键，输入 EGASP - Setup Guide，再点击搜索结果中的同名项目。
english.GuideOpenFailed=Could not open the guide. Open this file from File Explorer:
chinesesimplified.GuideOpenFailed=无法打开指南。请在文件资源管理器中打开以下文件：
english.ProgressTitle=Installing EGASP
chinesesimplified.ProgressTitle=正在安装 EGASP
english.ProgressDescription=Please wait while the selected options are applied.
chinesesimplified.ProgressDescription=正在应用您选择的安装选项，请稍候。
english.ExtractPayload=Extracting the bundled Python runtime and tools...
chinesesimplified.ExtractPayload=正在解压内置 Python 运行时和工具……
english.RegisterHosts=Installing files and applying the selected integrations...
chinesesimplified.RegisterHosts=正在部署文件并配置选定的集成……
english.Unsupported32Bit=EGASP detected the 32-bit spreadsheet applications listed below. The EGASP add-in requires an x64 edition. Installation can continue for the command-line tool and any compatible spreadsheet application.
chinesesimplified.Unsupported32Bit=检测到下列 32 位表格软件。EGASP 加载项仅支持 x64 版本。你仍可继续安装命令行工具，并在兼容的表格软件中使用加载项。
english.Unsupported32BitStatus=32-bit edition detected. Add-in unavailable.
chinesesimplified.Unsupported32BitStatus=检测到 32 位版本，无法启用加载项。

english.CloseHosts=Save your work and close the selected hosts and any host already using EGASP before continuing.
chinesesimplified.CloseHosts=继续前，请先保存工作并关闭选中的表格软件，以及已经使用 EGASP 的宿主。
english.ExcelFirstRun=Excel: restart Excel. If EGASP is missing, check File > Options > Add-ins > Excel Add-ins.
chinesesimplified.ExcelFirstRun=Excel：重新启动后验证公式。若没有加载项，请到「文件 → 选项 → 加载项」检查。
english.WpsFirstRun=WPS: use a VBA-capable x64 edition. After restarting, check Tools > Add-ins if EGASP is missing.
chinesesimplified.WpsFirstRun=WPS：需要支持 VBA 的 x64 版本。重启后若没有加载项，请到「工具 → 加载项」检查。
english.OfficeTrust=If macros are blocked, follow your organization’s trust policy. After installing, press the Windows key, type EGASP - Setup Guide, and select the matching result for details.
chinesesimplified.OfficeTrust=若宏被拦截，请遵循组织的信任策略。安装后按 Windows 键，输入 EGASP - Setup Guide，再打开搜索结果中的同名项目查看详情。

english.CliFirstRun=Open a new terminal and run egasp --version.
chinesesimplified.CliFirstRun=请打开新终端，运行 egasp --version。
english.StartFirstRun=You can open EGASP from the Start menu.
chinesesimplified.StartFirstRun=可从开始菜单打开 EGASP。

[Tasks]
Name: "excel"; Description: "{cm:ExcelTask}"; GroupDescription: "{cm:HostGroup}"
Name: "wps"; Description: "{cm:WpsTask}"; GroupDescription: "{cm:HostGroup}"
Name: "clipath"; Description: "{cm:CliTask}"

[Icons]
Name: "{autoprograms}\EGASP"; Filename: "{app}\addin\egasp.exe"; WorkingDir: "{userdocs}"
Name: "{autoprograms}\EGASP - Setup Guide"; Filename: "{app}\EGASP-First-Run.txt"

[Dirs]
; PowerShell 会先创建安装目录，仍需让卸载器在目录为空时清理它。
Name: "{app}"; Flags: uninsalwaysuninstall

[Files]
Source: "{#Payload}\*"; DestDir: "{tmp}\egasp-payload"; Excludes: "build\*,__pycache__\*,*.pyc"; Flags: recursesubdirs dontcopy
Source: "spreadsheet_install.ps1"; DestDir: "{tmp}"; Flags: dontcopy
Source: "spreadsheet_install.ps1"; DestDir: "{app}"; Flags: ignoreversion

Source: "..\..\docs\windows-first-run.txt"; DestDir: "{app}"; DestName: "EGASP-First-Run.txt"; Flags: ignoreversion

[Code]
var
  RegisteredHosts, AvailableHosts, Hosts32Bit: String;
  CliOnPath: Boolean;
  WorkPage: TOutputMarqueeProgressWizardPage;
  GuideButton: TNewButton;

procedure OpenSetupGuide(Sender: TObject);
var
  GuidePath: String;
  ErrorCode: Integer;
begin
  GuidePath := ExpandConstant('{app}\EGASP-First-Run.txt');
  if not ShellExec('open', GuidePath, '', '', SW_SHOWNORMAL, ewNoWait, ErrorCode) then
    MsgBox(CustomMessage('GuideOpenFailed') + #13#10 + GuidePath, mbError, MB_OK);
end;

procedure InitializeWizard;
begin
  WizardForm.ReadyMemo.ScrollBars := ssVertical;
  WizardForm.ReadyMemo.WordWrap := True;
  WorkPage := CreateOutputMarqueeProgressPage(CustomMessage('ProgressTitle'), CustomMessage('ProgressDescription'));
  GuideButton := TNewButton.Create(WizardForm);
  GuideButton.Parent := WizardForm.FinishedPage;
  GuideButton.Caption := CustomMessage('OpenGuide');
  GuideButton.Width := ScaleX(150);
  GuideButton.Height := WizardForm.NextButton.Height;
  GuideButton.OnClick := @OpenSetupGuide;
end;

procedure AppendGuidance(var Notes: String; NewLine, Name: String; WriteToLog: Boolean);
var
  MessageText: String;
begin
  MessageText := CustomMessage(Name);
  Notes := Notes + NewLine + NewLine + MessageText;
  if WriteToLog then
    Log('EGASP-GUIDANCE: ' + MessageText);
end;

function SetupGuidance(NewLine: String; WriteToLog: Boolean): String;
var
  Notes: String;
begin
  Notes := '';
  AppendGuidance(Notes, NewLine, 'CloseHosts', WriteToLog);
  if WizardIsTaskSelected('excel') then
    AppendGuidance(Notes, NewLine, 'ExcelFirstRun', WriteToLog);
  if WizardIsTaskSelected('wps') then
    AppendGuidance(Notes, NewLine, 'WpsFirstRun', WriteToLog);
  if WizardIsTaskSelected('excel') or WizardIsTaskSelected('wps') then
    AppendGuidance(Notes, NewLine, 'OfficeTrust', WriteToLog);
  if WizardIsTaskSelected('clipath') then
    AppendGuidance(Notes, NewLine, 'CliFirstRun', WriteToLog)
  else
    AppendGuidance(Notes, NewLine, 'StartFirstRun', WriteToLog);
  Result := Notes;
end;

function UpdateReadyMemo(Space, NewLine, MemoUserInfoInfo, MemoDirInfo, MemoTypeInfo, MemoComponentsInfo,
  MemoGroupInfo, MemoTasksInfo: String): String;
begin
  Result := MemoDirInfo + NewLine + MemoTasksInfo + SetupGuidance(NewLine, False);
end;

function ApplyPayload(Action, ScriptPath: String): String;
var
  ResultCode, I: Integer;
  Args, FailureMessage, InstallSummary, ReportPath, HostSelection: String;
  Report: TArrayOfString;
  Started: Boolean;
begin
  Result := '';
  ReportPath := ExpandConstant('{localappdata}\EGASP\Logs\spreadsheet-') + Action + '-' +
    GetDateTimeString('yyyymmdd-hhnnss', '-', ':') + '.log';
  Args := '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' +
    ScriptPath + '" -Action ' + Action +
    ' -AppDirectory "' + ExpandConstant('{app}') + '" -LogFile "' + ReportPath + '"';
  if Action = 'Install' then begin
    Hosts32Bit := '';
    HostSelection := 'none';
    if WizardIsTaskSelected('excel') then
      HostSelection := 'excel';
    if WizardIsTaskSelected('wps') then begin
      if HostSelection = 'excel' then
        HostSelection := 'both'
      else
        HostSelection := 'wps';
    end;
    Args := Args + ' -Version "{#EGASPVersion}" -Payload "' + ExpandConstant('{tmp}\egasp-payload') +
      '" -HostSelection ' + HostSelection;
    if WizardIsTaskSelected('clipath') then
      Args := Args + ' -CliPath yes'
    else
      Args := Args + ' -CliPath no';
  end;
  Started := Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'), Args,
    '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  if LoadStringsFromFile(ReportPath, Report) then begin
    InstallSummary := '';
    for I := 0 to GetArrayLength(Report) - 1 do begin
      InstallSummary := InstallSummary + Report[I] + #13#10;
      if Pos('EGASP-HOSTS:', Report[I]) = 1 then
        RegisteredHosts := Copy(Report[I], 13, Length(Report[I]));
      if Pos('EGASP-AVAILABLE-HOSTS:', Report[I]) = 1 then
        AvailableHosts := Copy(Report[I], 23, Length(Report[I]));
      if Pos('EGASP-32BIT-HOSTS:', Report[I]) = 1 then
        Hosts32Bit := Copy(Report[I], Length('EGASP-32BIT-HOSTS:') + 1, Length(Report[I]));
      if Report[I] = 'EGASP-CLI-PATH:True' then
        CliOnPath := True;
    end;
    Log(InstallSummary);
  end;
  if (not Started) or (ResultCode <> 0) then begin
    if Action = 'Install' then
      FailureMessage := CustomMessage('InstallFailed')
    else
      FailureMessage := CustomMessage('UninstallFailed');
    Result := FailureMessage + #13#10 + InstallSummary + #13#10 + CustomMessage('LogPath') + ' ' + ReportPath;
  end;
end;

function HostStatus(Task, ClassName, Host: String): String;
begin
  if Pos(ClassName, RegisteredHosts) > 0 then
    Result := Host + ': 已注册，需重启 / Registered, restart required'
  else if not WizardIsTaskSelected(Task) then
    Result := Host + ': 未选 / Skipped'
  else if (Pos(ClassName, AvailableHosts) = 0) and (Pos(ClassName, Hosts32Bit) > 0) then
    Result := Host + ': ' + CustomMessage('Unsupported32BitStatus')
  else if Pos(ClassName, AvailableHosts) = 0 then
    Result := Host + ': 未检测到兼容版本 / No compatible host found'
  else
    Result := Host + ': 请查看安装日志 / See the setup log';
end;

procedure CurPageChanged(CurPageID: Integer);
var
  CliHint: String;
begin
  if CurPageID <> wpFinished then
    exit;
  if CliOnPath then
    CliHint := '新终端 / New terminal: egasp --version'
  else
    CliHint := '从开始菜单打开 EGASP / Open EGASP from Start';
  WizardForm.FinishedLabel.Caption :=
    'EGASP 已安装 / EGASP is installed' + #13#10 + CliHint + #13#10 +
    HostStatus('excel', 'Excel.Application', 'Excel') + #13#10 +
    HostStatus('wps', 'ket.Application', 'WPS');
  if RegisteredHosts <> '' then
    WizardForm.FinishedLabel.Caption := WizardForm.FinishedLabel.Caption + #13#10 +
      '试算 / Test: =EGASP("rho","vf",50%,25) → {#GoldenRhoText}';
  WizardForm.FinishedLabel.Caption := WizardForm.FinishedLabel.Caption + #13#10#13#10 +
    CustomMessage('FindGuide');
  WizardForm.AdjustLabelHeight(WizardForm.FinishedLabel);
  GuideButton.Left := WizardForm.FinishedLabel.Left;
  GuideButton.Top := WizardForm.FinishedLabel.Top + WizardForm.FinishedLabel.Height + ScaleY(8);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  UnsupportedHosts: String;
begin
  SetupGuidance(#13#10, True);
  if not WizardSilent then begin
    WorkPage.SetText(CustomMessage('ExtractPayload'), '');
    WorkPage.Show;
    WorkPage.Animate;
  end;
  try
    ExtractTemporaryFiles('{tmp}\egasp-payload\*');
    ExtractTemporaryFile('spreadsheet_install.ps1');
    if not WizardSilent then
      WorkPage.SetText(CustomMessage('RegisterHosts'), '');
    Result := ApplyPayload('Install', ExpandConstant('{tmp}\spreadsheet_install.ps1'));
  finally
    if not WizardSilent then
      WorkPage.Hide;
  end;
  if not WizardSilent and (Hosts32Bit <> '') then begin
    UnsupportedHosts := '';
    if Pos('Excel.Application', Hosts32Bit) > 0 then
      UnsupportedHosts := UnsupportedHosts + #13#10 + 'Microsoft Excel';
    if Pos('ket.Application', Hosts32Bit) > 0 then
      UnsupportedHosts := UnsupportedHosts + #13#10 + 'WPS Office';
    MsgBox(CustomMessage('Unsupported32Bit') + #13#10 + UnsupportedHosts, mbInformation, MB_OK);
  end;
end;

function IsPlainDirectory(Path: String): Boolean;
var
  Entry: TFindRec;
begin
  Result := False;
  if FindFirst(Path, Entry) then begin
    Result := (Entry.Attributes and FILE_ATTRIBUTE_DIRECTORY <> 0) and
      (Entry.Attributes and FILE_ATTRIBUTE_REPARSE_POINT = 0);
    FindClose(Entry);
  end;
end;

procedure DeleteInstallerLogs(LogDir, Action: String);
var
  Entry: TFindRec;
  Path: String;
begin
  if FindFirst(LogDir + '\spreadsheet-' + Action + '-????????-??????.log', Entry) then begin
    try
      repeat
        if Entry.Attributes and (FILE_ATTRIBUTE_DIRECTORY or FILE_ATTRIBUTE_REPARSE_POINT) = 0 then begin
          Path := LogDir + '\' + Entry.Name;
          if not DeleteFile(Path) then
            Log('Could not remove EGASP installer log: ' + Path);
        end;
      until not FindNext(Entry);
    finally
      FindClose(Entry);
    end;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Failure, DataDir, LogDir: String;
begin
  if CurUninstallStep = usUninstall then begin
    Failure := ApplyPayload('Uninstall', ExpandConstant('{app}\spreadsheet_install.ps1'));
    if Failure <> '' then
      RaiseException(Failure);
  end else if CurUninstallStep = usPostUninstall then begin
    DataDir := ExpandConstant('{localappdata}\EGASP');
    LogDir := DataDir + '\Logs';
    if IsPlainDirectory(DataDir) and IsPlainDirectory(LogDir) then begin
      DeleteInstallerLogs(LogDir, 'Install');
      DeleteInstallerLogs(LogDir, 'Uninstall');
      RemoveDir(LogDir);
      RemoveDir(DataDir);
    end;
  end;
end;
