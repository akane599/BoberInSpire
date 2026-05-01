; BoberInSpire installer - Inno Setup script
; Prerequisite: run build_standalone.bat first so dist\BoberInSpire exists.

#define MyAppName "BoberInSpire"
#define MyAppVersion "2.0.0"
#define MyAppPublisher "BoberInSpire"
#define MyAppURL "https://github.com/your-repo/BoberInSpire"
#define MyAppExeName "BoberInSpireOverlay.exe"
#define MyAppLauncher "run_overlay.bat"

[Setup]
AppId={{BoberInSpire-2025-STS2}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=dist
OutputBaseFilename=BoberInSpire_Setup_{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Standalone advisor bundle - must exist after build_standalone.bat
Source: "dist\BoberInSpire\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\BoberInSpire Advisor"; Filename: "{app}\{#MyAppLauncher}"; WorkingDir: "{app}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\BoberInSpire Advisor"; Filename: "{app}\{#MyAppLauncher}"; WorkingDir: "{app}"; Tasks: desktopicon

[UninstallDelete]
Type: dirifempty; Name: "{app}"
