; Olitin Studio 0.5.61 Windows Installer Script for Inno Setup (https://jrsoftware.org/isinfo.php)
; To build dist\OlitinStudioSetup-0.5.61.exe:
;   1. In PowerShell inside Current\olitin-studio\, run:  .\build_windows.ps1 -Bundle
;   2. Open Current\installer\OlitinStudioSetup.iss in Inno Setup Compiler and press Ctrl+F9 (Compile).

#define MyAppName "Olitin Studio"
#define MyAppVersion "0.5.61"
#define MyAppPublisher "Olitin Language Project (@baturai & Contributors)"
#define MyAppExeName "olitin-studio.exe"

[Setup]
AppId={{B4F7C892-3E1A-4D65-A209-9F4C1E8B7301}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\Olitin Studio
DefaultGroupName=Olitin Studio
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=OlitinStudioSetup-{#MyAppVersion}
SetupIconFile=..\assets\olitin.ico
UninstallDisplayIcon={app}\olitin.ico
Compression=lzma2/ultra64
SolidCompression=yes
ChangesAssociations=yes
WizardStyle=modern

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a Desktop shortcut for Olitin Studio / Masaüstüne kısayol ekle"; GroupDescription: "Shortcuts:"
Name: "contextmenu"; Description: "Add 'Edit in Olitin Studio' to .oli/.olitin right-click menu / Sağ tık menüsüne ekle"; GroupDescription: "Windows Integration:"

[InstallDelete]
Type: files; Name: "{group}\Olitin Studio *.lnk"
Type: files; Name: "{autodesktop}\Olitin Studio *.lnk"

[Files]
Source: "..\olitin-studio\build\dist-windows\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Olitin Studio {#MyAppVersion}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\olitin.ico"
Name: "{group}\Uninstall Olitin Studio"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Olitin Studio {#MyAppVersion}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\olitin.ico"; Tasks: desktopicon

[Registry]
; Right-click -> "Olitin Studio ile Düzenle" on .oli and .olitin files (does not overwrite double-click Run in Olitin)
Root: HKA; Subkey: "Software\Classes\Olitin.SourceFile\shell\OlitinStudio"; ValueType: string; ValueName: ""; ValueData: "Olitin Studio ile Düzenle"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\Olitin.SourceFile\shell\OlitinStudio"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\olitin.ico"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\Olitin.SourceFile\shell\OlitinStudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: contextmenu

Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.oli\shell\OlitinStudio"; ValueType: string; ValueName: ""; ValueData: "Olitin Studio ile Düzenle"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.oli\shell\OlitinStudio"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\olitin.ico"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.oli\shell\OlitinStudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: contextmenu

Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.olitin\shell\OlitinStudio"; ValueType: string; ValueName: ""; ValueData: "Olitin Studio ile Düzenle"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.olitin\shell\OlitinStudio"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\olitin.ico"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.olitin\shell\OlitinStudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: contextmenu

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
