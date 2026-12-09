; Inno Setup script - built by GitHub Actions:
;   ISCC.exe /DAppVersion=1.2.3 installer\installer.iss
; Output: release\YouTubeDownloader-Setup.exe

#define AppName "YouTube Downloader"
#define AppExeName "YouTubeDownloader.exe"
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
; Never change AppId - it is how Windows recognises upgrades of the same app.
AppId={{749E1F43-1B26-4BAB-A821-1BAD55E7E7C4}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=..\release
OutputBaseFilename=YouTubeDownloader-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; Per-user install by default (no admin prompt, so in-app updates are seamless).
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#AppExeName}
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\{#AppExeName}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
; Normal install: offer to launch at the end.
Filename: "{app}\{#AppExeName}"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent
; In-app update (silent install): relaunch automatically.
Filename: "{app}\{#AppExeName}"; Flags: nowait; Check: WizardSilent
