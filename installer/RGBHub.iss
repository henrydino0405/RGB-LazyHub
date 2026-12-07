; RGB Hub installer (Inno Setup 6). Built by build.ps1, which passes AppVersion, DistDir and OpenRGBDir.

#define AppName "RGB Hub"
#define AppExe "RGB Hub.exe"
#ifndef AppVersion
  #error Run build.ps1 instead of compiling this file directly
#endif

[Setup]
AppId={{8C3F2A51-6D2B-4E8A-9B7C-2F1E5D4A3B60}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppName}
VersionInfoVersion={#AppVersion}
; RGB Hub and OpenRGB can run as administrator, so they must be where only administrators can change
; them. That is also why another folder cannot be chosen.
PrivilegesRequired=admin
DisableDirPage=yes
UsePreviousAppDir=no
DefaultDirName={autopf}\{#AppName}
DisableWelcomePage=no
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=RGB_Hub_Setup_{#AppVersion}
SetupIconFile=..\rgbhub.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=no
; Preselects the language of Windows
ShowLanguageDialog=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "zh"; MessagesFile: "compiler:Default.isl,ChineseTraditional.isl"

[Messages]
en.WelcomeLabel2=This will install [name/ver] on your computer.%n%nRGB Hub uses OpenRGB to control the lighting of your motherboard, graphics card, memory, mouse and more from one window.%n%nBefore you continue, turn off lighting control in other RGB software such as Armoury Crate.
en.ConfirmUninstall=Are you sure you want to remove %1?%n%nYour lighting settings are kept, in case you install it again.

[CustomMessages]
en.DesktopIcon=Create a desktop shortcut
en.Shortcuts=Shortcuts:
en.LaunchApp=Start RGB Hub now

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopIcon}"; GroupDescription: "{cm:Shortcuts}"

[InstallDelete]
; Remove libraries of the previous version
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#DistDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#OpenRGBDir}\*"; DestDir: "{app}\openrgb"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\rgbhub.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "..\THIRD_PARTY.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "helper.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "helper.ps1"; Flags: dontcopy

[Dirs]
Name: "{app}\openrgb-config"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\openrgb-config"

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; IconFilename: "{app}\rgbhub.ico"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; IconFilename: "{app}\rgbhub.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchApp}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ""{app}\helper.ps1"" -Uninstall"; Flags: runhidden waituntilterminated; RunOnceId: "StopRGBHub"

[Code]
// Close RGB Hub and OpenRGB first, because files in use cannot be replaced
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
begin
  ExtractTemporaryFile('helper.ps1');
  Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'), '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + ExpandConstant('{tmp}\helper.ps1') + '"',
       '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Result := '';
end;
