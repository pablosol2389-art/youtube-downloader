; Inno Setup script for Windows builds:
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
; Per-user install by default to avoid requiring administrator access.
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
; Install missing runtime helpers by default when WinGet is available.
Filename: "{sys}\cmd.exe"; Parameters: "/c winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements"; Description: "Install FFmpeg (required) with WinGet"; StatusMsg: "Installing FFmpeg..."; Flags: postinstall runasoriginaluser waituntilterminated skipifsilent; Check: IsWingetAvailable and IsFFmpegMissing
Filename: "{sys}\cmd.exe"; Parameters: "/c winget install -e --id DenoLand.Deno --accept-source-agreements --accept-package-agreements"; Description: "Install Deno with WinGet"; StatusMsg: "Installing Deno..."; Flags: postinstall runasoriginaluser waituntilterminated skipifsilent; Check: IsWingetAvailable and IsDenoMissing
; Normal install: offer to launch at the end.
Filename: "{app}\{#AppExeName}"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent

[Code]
function IsCommandAvailable(const Command: String): Boolean;
var
  ResultCode: Integer;
begin
  Result := Exec(ExpandConstant('{sys}\cmd.exe'), '/C where ' + Command + ' > nul 2>&1', '',
    SW_HIDE, ewWaitUntilTerminated, ResultCode) and (ResultCode = 0);
end;

function IsWingetAvailable: Boolean;
begin
  Result := IsCommandAvailable('winget');
end;

function IsFFmpegMissing: Boolean;
begin
  Result := (not IsCommandAvailable('ffmpeg')) or (not IsCommandAvailable('ffprobe'));
end;

function IsDenoMissing: Boolean;
begin
  Result := not IsCommandAvailable('deno');
end;
