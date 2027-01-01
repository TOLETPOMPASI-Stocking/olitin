; Olitin 0.5.61 Windows Installer Script for Inno Setup (https://jrsoftware.org/isinfo.php)
; To build OlitinSetup-0.5.61.exe:
;   1. Make sure olitin.exe exists in Current\ (run installer\install_olitin.bat once to build it).
;   2. Open Current\installer\OlitinSetup.iss in Inno Setup Compiler and press Ctrl+F9 (Compile).

#define MyAppName "Olitin"
#define MyAppVersion "0.5.61"
#define MyAppPublisher "Olitin Language Project"
#define MyAppExeName "olitin.exe"

[Setup]
AppId={{8A9D4F21-7C3B-4E12-9F54-2B8E1C4D9050}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\Olitin
DefaultGroupName=Olitin
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=OlitinSetup-{#MyAppVersion}
SetupIconFile=..\assets\olitin.ico
UninstallDisplayIcon={app}\assets\olitin.ico
Compression=lzma2
SolidCompression=yes
ChangesEnvironment=yes
ChangesAssociations=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "addtopath"; Description: "Add Olitin to PATH (run 'olitin' from any CMD/PowerShell)"; GroupDescription: "System Integration:"
Name: "assocfiles"; Description: "Associate .oli and .olitin files with Olitin icon and runner"; GroupDescription: "System Integration:"
Name: "desktopicon"; Description: "Create a Desktop shortcut for Olitin REPL"; GroupDescription: "Shortcuts:"
Name: "vscodeext"; Description: "Install Olitin VS Code Extension (if VS Code is installed)"; GroupDescription: "Editor Integration:"

[InstallDelete]
; Automatically remove older versioned shortcuts before creating the new one
Type: files; Name: "{group}\Olitin *.lnk"
Type: files; Name: "{autodesktop}\Olitin *.lnk"

[Files]
Source: "..\olitin.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\olitin.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\olitin_run_file.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\src\*"; DestDir: "{app}\src"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\python\*"; DestDir: "{app}\python"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\assets\*"; DestDir: "{app}\assets"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\examples\*"; DestDir: "{app}\examples"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\vscode-extension\olitin-vscode-0.5.61.vsix"; DestDir: "{app}\vscode-extension"; Flags: ignoreversion

[Icons]
Name: "{group}\Olitin {#MyAppVersion}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\assets\olitin.ico"
Name: "{group}\Uninstall Olitin"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Olitin {#MyAppVersion}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\assets\olitin.ico"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\Olitin.SourceFile"; ValueType: string; ValueName: ""; ValueData: "Olitin Source File"; Flags: uninsdeletekey; Tasks: assocfiles
Root: HKA; Subkey: "Software\Classes\Olitin.SourceFile\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: """{app}\assets\olitin.ico"",0"; Tasks: assocfiles
Root: HKA; Subkey: "Software\Classes\Olitin.SourceFile\shell\open"; ValueType: string; ValueName: ""; ValueData: "Run in Olitin"; Tasks: assocfiles
Root: HKA; Subkey: "Software\Classes\Olitin.SourceFile\shell\open"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\assets\olitin.ico"""; Tasks: assocfiles
Root: HKA; Subkey: "Software\Classes\Olitin.SourceFile\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" --pause ""%1"" %*"; Tasks: assocfiles
Root: HKA; Subkey: "Software\Classes\.oli"; ValueType: string; ValueName: ""; ValueData: "Olitin.SourceFile"; Flags: uninsdeletevalue; Tasks: assocfiles
Root: HKA; Subkey: "Software\Classes\.olitin"; ValueType: string; ValueName: ""; ValueData: "Olitin.SourceFile"; Flags: uninsdeletevalue; Tasks: assocfiles

[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -Command ""$p=[Environment]::GetEnvironmentVariable('Path','User'); $a='{app}'; $list=@(); if ($p) {{ $list=@($p -split ';' | Where-Object {{ $_ -and $_.Trim() -ne '' }) }; if ($list -notcontains $a) {{ [Environment]::SetEnvironmentVariable('Path', (($list + $a) -join ';'), 'User') }"""; Flags: runhidden; Tasks: addtopath
Filename: "cmd.exe"; Parameters: "/C where code >nul 2>nul && code --install-extension ""{app}\vscode-extension\olitin-vscode-0.5.61.vsix"" --force"; Flags: runhidden; Tasks: vscodeext

[UninstallRun]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -Command ""$p=[Environment]::GetEnvironmentVariable('Path','User'); if ($p) {{ $new=($p -split ';' | Where-Object {{ $_ -and $_.TrimEnd('\') -ine '{app}'.TrimEnd('\') }) -join ';'; [Environment]::SetEnvironmentVariable('Path', $new, 'User') }"""; Flags: runhidden; RunOnceId: "RemoveOlitinPath"
