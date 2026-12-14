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
AppMutex=Local\MouseProStudio2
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
