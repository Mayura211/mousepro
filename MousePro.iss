[Setup]
AppId=Mayura211.MousePro2
AppName=MousePro
AppVersion={#Version}
AppPublisher=Mayura211
AppPublisherURL=https://github.com/Mayura211/mousepro
DefaultDirName={localappdata}\Programs\MousePro
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
WizardStyle=modern
OutputDir=dist
OutputBaseFilename=MousePro_Setup
UninstallDisplayIcon={app}\MousePro.exe
Compression=lzma2/fast
CloseApplications=yes
RestartApplications=no
ArchitecturesAllowed=x64compatible

[Tasks]
Name: "startup"; Description: "Start MousePro in the system tray when I sign in"
Name: "desktop"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "dist\MousePro.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{userprograms}\MousePro"; Filename: "{app}\MousePro.exe"
Name: "{userdesktop}\MousePro"; Filename: "{app}\MousePro.exe"; Tasks: desktop
Name: "{userstartup}\MousePro"; Filename: "{app}\MousePro.exe"; Parameters: "--tray"; Tasks: startup

[InstallDelete]
Type: files; Name: "{userstartup}\MousePro.lnk"; Check: not WizardIsTaskSelected('startup')
Type: files; Name: "{userdesktop}\MousePro.lnk"; Check: not WizardIsTaskSelected('desktop')

[Run]
Filename: "{app}\MousePro.exe"; Description: "Launch MousePro"; Flags: nowait postinstall skipifsilent
Filename: "{app}\MousePro.exe"; Flags: nowait; Check: Updating and not TestingUpdate

Filename: "{app}\MousePro.exe"; Parameters: "--smoke"; Flags: waituntilterminated; Check: Updating and TestingUpdate
[Code]
function TestingUpdate: Boolean;
begin
  Result := ExpandConstant('{param:TESTUPDATE|0}') = '1';
end;
function Updating: Boolean;
begin
  Result := ExpandConstant('{param:MOUSEPROUPDATE|0}') = '1';
end;

function AppClosed: Boolean;
var
  I: Integer;
begin
  for I := 1 to 100 do begin
    if not CheckForMutexes('Local\MouseProStudio2') then begin
      Result := True;
      Exit;
    end;
    if not Updating then Break;
    Sleep(150);
  end;
  MsgBox('Exit MousePro from the system tray and try again.', mbError, MB_OK);
  Result := False;
end;

function InitializeSetup: Boolean;
begin
  Result := AppClosed;
  if Result and Updating then Sleep(800);
end;

function InitializeUninstall: Boolean;
begin
  Result := AppClosed;
end;
