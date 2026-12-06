; BEE's Windows installer (Inno Setup 6). Built by the release CI:
;   iscc /DVersion=1.0.0 /DSource=..\..\dist\bee.exe packaging\windows\bee.iss
; Installs for the current user only (no admin rights needed), with a Start-menu
; entry, an optional desktop icon and start at login, and an uninstaller.

#ifndef Version
  #define Version "0.0.0"
#endif
#ifndef Source
  #define Source "..\..\dist\bee.exe"
#endif

[Setup]
AppId={{6A1E3C2B-7F4D-4E8A-9B1C-2D5E8F0A3C71}
AppName=BEE
AppVersion={#Version}
AppVerName=BEE {#Version}
AppPublisher=BEE
AppPublisherURL=https://github.com/batool615/BEE
DefaultDirName={autopf}\BEE
DefaultGroupName=BEE
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\dist
OutputBaseFilename=bee-{#Version}-setup
SetupIconFile=..\icons\bee.ico
UninstallDisplayIcon={app}\bee.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Put BEE on the desktop"
Name: "startatlogin"; Description: "Start BEE when I log in"

[Files]
Source: "{#Source}"; DestDir: "{app}"; DestName: "bee.exe"; Flags: ignoreversion
Source: "..\..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\BEE"; Filename: "{app}\bee.exe"
Name: "{group}\Uninstall BEE"; Filename: "{uninstallexe}"
Name: "{userdesktop}\BEE"; Filename: "{app}\bee.exe"; Tasks: desktopicon

[Registry]
; The same value his own "Start at login" setting uses, so the two agree.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "BEE"; ValueData: """{app}\bee.exe"""; Tasks: startatlogin; Flags: uninsdeletevalue

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /IM bee.exe /F"; Flags: runhidden; RunOnceId: "StopBEE"

[Code]
// Remove the start-at-login value even if it was set from his settings rather
// than by this installer. (What he remembers, in %APPDATA%\BEE, is kept.)
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', 'BEE');
end;

[Run]
Filename: "{app}\bee.exe"; Description: "Start BEE now"; Flags: nowait postinstall skipifsilent
