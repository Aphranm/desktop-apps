#define MyAppName "Book2Audio"
#define MyAppVersion "2.0.0"
#define MyAppPublisher "Aphratuss"
#define MyAppSupportEmail "aphratuss@gmail.com"
#define MyAppExeName "Book2Audio.exe"

[Setup]
AppId={{8F5C2C4E-7D6A-4B2E-9A1C-3E7F9B2D4A61}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppContact={#MyAppSupportEmail}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
LicenseFile=TERMS.txt
SetupIconFile=app_icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
AllowNoIcons=yes
OutputDir=installer_out
OutputBaseFilename=Book2Audio-Setup
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "dist\Book2Audio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "models\kokoro-en-v0_19\*"; DestDir: "{app}\models\kokoro-en-v0_19"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "models\sherpa-onnx-pocket-tts-int8-2026-01-26\*"; DestDir: "{app}\models\sherpa-onnx-pocket-tts-int8-2026-01-26"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "TERMS.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent