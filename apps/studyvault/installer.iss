; ============================================================================
; Study Progress Identifier v2 - Inno Setup installer script
; Branding: aphratuss (aphratuss@gmail.com)
;
; Build order:
;   1. .\build_exe.ps1        -> dist\StudyProgressIdentifier.exe (the app)
;   2. ISCC.exe installer.iss -> dist_installer\StudyProgressIdentifier_Setup.exe
;
; Two separate artifacts:
;   * Setup to distribute : dist_installer\StudyProgressIdentifier_Setup.exe
;   * Installed app       : %LOCALAPPDATA%\Programs\Study Progress Identifier\StudyProgressIdentifier.exe
;
; Per-user install (PrivilegesRequired=lowest): no admin/UAC prompt.
; The encrypted vault at %APPDATA%\StudyProgressIdentifierV2\vault.spiv is
; NEVER referenced by [Files], [InstallDelete], or [UninstallDelete], so
; setup, upgrades, and uninstall leave the user's encrypted data untouched.
; ============================================================================

#define MyAppName "Study Progress Identifier"
#define MyAppVersion "2.0.0"
#define MyAppPublisher "aphratuss"
#define MyAppContact "aphratuss@gmail.com"
#define MyAppExeName "StudyProgressIdentifier.exe"
#define MyAppExeSource "dist\" + MyAppExeName

#if !FileExists(AddBackslash(SourcePath) + MyAppExeSource)
  #error "dist\StudyProgressIdentifier.exe was not found. Run .\build_exe.ps1 before compiling installer.iss."
#endif

[Setup]
; Unique, stable identifier for this application (do not change between releases).
AppId={{09EF7250-9813-4729-87DA-8E3BAF4F7B8A}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} v{#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL=mailto:aphratuss@gmail.com
AppSupportURL=mailto:aphratuss@gmail.com
AppContact={#MyAppContact}

; Version resource embedded in StudyProgressIdentifier_Setup.exe
VersionInfoVersion={#MyAppVersion}.0
VersionInfoProductVersion={#MyAppVersion}
VersionInfoProductName={#MyAppName}
VersionInfoDescription={#MyAppName} Setup
VersionInfoCompany={#MyAppPublisher}
VersionInfoCopyright=Copyright (C) 2026 {#MyAppPublisher}

; Per-user installation without an admin prompt.
PrivilegesRequired=lowest
; The bundled app is 64-bit (x64-compatible, including Windows on ARM emulation).
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Installed app: %LOCALAPPDATA%\Programs\Study Progress Identifier\StudyProgressIdentifier.exe
DefaultDirName={localappdata}\Programs\Study Progress Identifier
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
UsePreviousAppDir=yes
AllowNoIcons=yes

; Output: dist_installer\StudyProgressIdentifier_Setup.exe
OutputDir=dist_installer
OutputBaseFilename=StudyProgressIdentifier_Setup
SetupIconFile=assets\logo.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}

Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
MinVersion=10.0
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce

[Files]
; Only the standalone app is installed. User data is never packaged or copied.
Source: "{#MyAppExeSource}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Comment: "Encrypted study progress tracker for {#MyAppPublisher}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon; Comment: "Encrypted study progress tracker for {#MyAppPublisher}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent

; ----------------------------------------------------------------------------
; NOTE: There is deliberately no [UninstallDelete] section.
; %APPDATA%\StudyProgressIdentifierV2\vault.spiv is managed solely by the app
; and must survive uninstall so a reinstall can unlock the same encrypted vault.
; ----------------------------------------------------------------------------

[Code]
function IsWebView2RuntimeInstalled(): Boolean;
var
  Version: String;
begin
  { Per-user install }
  Result :=
    RegQueryStringValue(HKCU,
      'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}',
      'pv', Version) and (Version <> '') and (Version <> '0.0.0.0');

  { Per-machine install (Edge Update is 32-bit, hence the WOW6432Node path) }
  if not Result then
    Result :=
      RegQueryStringValue(HKLM64,
        'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}',
        'pv', Version) and (Version <> '') and (Version <> '0.0.0.0');

  { Fallback for native 32-bit registry view }
  if not Result then
    Result :=
      RegQueryStringValue(HKLM32,
        'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}',
        'pv', Version) and (Version <> '') and (Version <> '0.0.0.0');
end;

function InitializeSetup(): Boolean;
begin
  Result := True;
  if (not IsWebView2RuntimeInstalled()) and (not WizardSilent()) then
  begin
    if MsgBox(
      'Microsoft Edge WebView2 Runtime was not detected on this PC.' + #13#10#13#10 +
      'Study Progress Identifier uses WebView2 to display its interface. ' +
      'You can continue, but the app may not open until the free WebView2 Runtime is installed.' + #13#10#13#10 +
      'Continue with the installation anyway?',
      mbConfirmation, MB_YESNO) = IDNO then
      Result := False;
  end;
end;
