param(
    [switch]$Silent,
    [switch]$RebuildExe
)

$ErrorActionPreference = "Stop"
$OlitinRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$IconPath = Join-Path $OlitinRoot "assets\olitin.ico"
$OlitinExe = Join-Path $OlitinRoot "olitin.exe"
$OlitinBat = Join-Path $OlitinRoot "olitin.bat"
$RunFileBat = Join-Path $OlitinRoot "olitin_run_file.bat"

# Read version dynamically from src\olitin\__init__.py
$Version = "0.5.1"
$initFile = Join-Path $OlitinRoot "src\olitin\__init__.py"
if (Test-Path $initFile) {
    $initText = Get-Content -Path $initFile -Raw -Encoding UTF8
    if ($initText -match '__version__\s*=\s*["'']([^"'']+)["'']') {
        $Version = $Matches[1]
    }
}

Write-Host "=== Olitin $Version Windows Setup ===" -ForegroundColor Cyan
Write-Host "Install folder: $OlitinRoot" -ForegroundColor Gray

# 1. Build native olitin.exe with embedded olitin.ico (fixes CMD taskbar icon)
$needsBuild = $RebuildExe -or (-not (Test-Path $OlitinExe))
if ((-not $needsBuild) -and (Test-Path $IconPath)) {
    if ((Get-Item $IconPath).LastWriteTime -gt (Get-Item $OlitinExe).LastWriteTime) {
        $needsBuild = $true
    }
}

$csc = @(
    "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe",
    "C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1

if ($needsBuild -and $csc) {
    Write-Host "Building native olitin.exe with Olitin icon..." -ForegroundColor Cyan
    $launcherCs = @'
using System;
using System.Diagnostics;
using System.IO;
using System.Text;

class OlitinLauncher {
    static string Quote(string s) {
        if (s.Length > 0 && s.IndexOfAny(new[] { ' ', '\t', '\n', '\v', '"' }) == -1) return s;
        var sb = new StringBuilder("\"");
        int bs = 0;
        foreach (char c in s) {
            if (c == '\\') { bs++; }
            else if (c == '"') { sb.Append('\\', bs * 2 + 1).Append('"'); bs = 0; }
            else { sb.Append('\\', bs).Append(c); bs = 0; }
        }
        sb.Append('\\', bs * 2).Append('"');
        return sb.ToString();
    }

    static int Main(string[] args) {
        Console.CancelKeyPress += (s, e) => { e.Cancel = true; };
        bool pauseAfter = false;
        int startIdx = 0;
        if (args.Length > 0 && args[0] == "--pause") {
            pauseAfter = true;
            startIdx = 1;
            try { Console.OutputEncoding = Encoding.UTF8; } catch { }
        }

        string root = AppDomain.CurrentDomain.BaseDirectory;
        string py = Path.Combine(root, "python", "python.exe");
        string src = Path.Combine(root, "src");
        string oldPp = Environment.GetEnvironmentVariable("PYTHONPATH");
        Environment.SetEnvironmentVariable("PYTHONPATH", string.IsNullOrEmpty(oldPp) ? src : src + ";" + oldPp);

        var argSb = new StringBuilder("-m olitin");
        for (int i = startIdx; i < args.Length; i++) {
            argSb.Append(' ').Append(Quote(args[i]));
        }

        var psi = new ProcessStartInfo(py, argSb.ToString());
        psi.UseShellExecute = false;
        var p = Process.Start(psi);
        p.WaitForExit();

        if (pauseAfter) {
            Console.WriteLine();
            Console.Write("Press any key to exit...");
            try { Console.ReadKey(true); } catch { }
        }
        return p.ExitCode;
    }
}
'@
    $tempCs = Join-Path $OlitinRoot "olitin_launcher_tmp.cs"
    Set-Content -Path $tempCs -Value $launcherCs -Encoding ASCII
    try {
        $cscArgs = @("/nologo", "/target:exe", "/optimize+", "/out:$OlitinExe")
        if (Test-Path $IconPath) {
            $cscArgs += "/win32icon:$IconPath"
        }
        $cscArgs += $tempCs
        & $csc @cscArgs
        if ($LASTEXITCODE -eq 0 -and (Test-Path $OlitinExe)) {
            Write-Host "[OK] Built olitin.exe with embedded icon." -ForegroundColor Green
        } else {
            Write-Host "[WARN] Could not compile olitin.exe, falling back to olitin.bat." -ForegroundColor Yellow
        }
    } finally {
        if (Test-Path $tempCs) { Remove-Item $tempCs -Force -ErrorAction SilentlyContinue }
    }
} elseif (Test-Path $OlitinExe) {
    Write-Host "[OK] Using existing olitin.exe." -ForegroundColor Green
} else {
    Write-Host "[WARN] .NET csc.exe not found, falling back to olitin.bat." -ForegroundColor Yellow
}

$UseExe = Test-Path $OlitinExe
$TargetLauncher = if ($UseExe) { $OlitinExe } else { $OlitinBat }
$OpenCommand = if ($UseExe) { "`"$OlitinExe`" --pause `"%1`" %*" } else { "`"$RunFileBat`" `"%1`" %*" }

# 2. Safely add OlitinRoot to User PATH (avoids setx 1024-char truncation)
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if (-not $userPath) { $userPath = "" }
$parts = $userPath -split ";" | Where-Object { $_ -and $_.Trim() -ne "" }
$exists = $parts | Where-Object { $_.TrimEnd("\") -ieq $OlitinRoot.TrimEnd("\") }
if (-not $exists) {
    $newPath = ($parts + $OlitinRoot) -join ";"
    [Environment]::SetEnvironmentVariable("Path", $newPath, "User")
    Write-Host "[OK] Added to User PATH." -ForegroundColor Green
} else {
    Write-Host "[OK] Already in User PATH." -ForegroundColor Green
}

# 3. Register .oli and .olitin file types & icon in HKCU (No Admin required)
$progId = "Olitin.SourceFile"
$classesRoot = "HKCU:\Software\Classes"

New-Item -Path "$classesRoot\$progId" -Force | Out-Null
Set-ItemProperty -Path "$classesRoot\$progId" -Name "(Default)" -Value "Olitin Source File"
New-Item -Path "$classesRoot\$progId\DefaultIcon" -Force | Out-Null
Set-ItemProperty -Path "$classesRoot\$progId\DefaultIcon" -Name "(Default)" -Value "`"$IconPath`",0"

New-Item -Path "$classesRoot\$progId\shell\open" -Force | Out-Null
Set-ItemProperty -Path "$classesRoot\$progId\shell\open" -Name "(Default)" -Value "Run in Olitin"
Set-ItemProperty -Path "$classesRoot\$progId\shell\open" -Name "Icon" -Value "`"$IconPath`""
New-Item -Path "$classesRoot\$progId\shell\open\command" -Force | Out-Null
Set-ItemProperty -Path "$classesRoot\$progId\shell\open\command" -Name "(Default)" -Value $OpenCommand

foreach ($ext in @(".oli", ".olitin")) {
    New-Item -Path "$classesRoot\$ext" -Force | Out-Null
    Set-ItemProperty -Path "$classesRoot\$ext" -Name "(Default)" -Value $progId
    Set-ItemProperty -Path "$classesRoot\$ext" -Name "PerceivedType" -Value "text"
}
Write-Host "[OK] Registered .oli and .olitin file icons and double-click runner." -ForegroundColor Green

# 4. Remove old Start Menu / Desktop shortcuts and create fresh Olitin $Version shortcut
try {
    $startMenu = Join-Path ([Environment]::GetFolderPath("Programs")) "Olitin"
    New-Item -ItemType Directory -Path $startMenu -Force | Out-Null
    Get-ChildItem -Path $startMenu -Filter "Olitin*.lnk" -ErrorAction SilentlyContinue | Remove-Item -Force

    $ws = New-Object -ComObject WScript.Shell
    $sc = $ws.CreateShortcut((Join-Path $startMenu "Olitin $Version.lnk"))
    $sc.TargetPath = $TargetLauncher
    $sc.WorkingDirectory = $OlitinRoot
    $sc.IconLocation = "$IconPath,0"
    $sc.Description = "Olitin $Version Interactive Console (REPL)"
    $sc.Save()
    Write-Host "[OK] Updated Start Menu shortcut: Olitin $Version -> $(Split-Path $TargetLauncher -Leaf)" -ForegroundColor Green

    # If user previously had an older Desktop shortcut, update it too
    $desktop = [Environment]::GetFolderPath("Desktop")
    $oldDesktop = Get-ChildItem -Path $desktop -Filter "Olitin *.lnk" -ErrorAction SilentlyContinue
    if ($oldDesktop) {
        $oldDesktop | Remove-Item -Force
        $dsc = $ws.CreateShortcut((Join-Path $desktop "Olitin $Version.lnk"))
        $dsc.TargetPath = $TargetLauncher
        $dsc.WorkingDirectory = $OlitinRoot
        $dsc.IconLocation = "$IconPath,0"
        $dsc.Description = "Olitin $Version Interactive Console (REPL)"
        $dsc.Save()
        Write-Host "[OK] Updated Desktop shortcut: Olitin $Version" -ForegroundColor Green
    }
} catch {
    Write-Host "[WARN] Could not update shortcuts: $_" -ForegroundColor Yellow
}

# 5. Refresh Windows Explorer icon cache & environment
try {
    $sig = @"
    [DllImport("shell32.dll", CharSet = CharSet.Auto, SetLastError = true)]
    public static extern void SHChangeNotify(int wEventId, uint uFlags, IntPtr dwItem1, IntPtr dwItem2);
    [DllImport("user32.dll", SetLastError = true, CharSet = CharSet.Auto)]
    public static extern IntPtr SendMessageTimeout(IntPtr hWnd, uint Msg, UIntPtr wParam, string lParam, uint fuFlags, uint uTimeout, out UIntPtr lpdwResult);
"@
    $winApi = Add-Type -MemberDefinition $sig -Name "OlitinShellRefresh" -Namespace "Olitin" -PassThru
    $winApi::SHChangeNotify(0x08000000, 0x0000, [IntPtr]::Zero, [IntPtr]::Zero)
    $res = [UIntPtr]::Zero
    $winApi::SendMessageTimeout([IntPtr]0xFFFF, 0x001A, [UIntPtr]::Zero, "Environment", 2, 3000, [ref]$res) | Out-Null
    Write-Host "[OK] Refreshed Windows Explorer icons and PATH." -ForegroundColor Green
} catch {
    Write-Host "[WARN] Icon refresh notice: restart Explorer or reopen terminals to see changes." -ForegroundColor Yellow
}

# 6. Auto-install latest VS Code extension (.vsix) if `code` CLI is available
$vsixDir = Join-Path $OlitinRoot "vscode-extension"
$vsixFile = Get-ChildItem -Path $vsixDir -Filter "*.vsix" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
$codeCmd = Get-Command code -ErrorAction SilentlyContinue
if ($codeCmd -and $vsixFile) {
    Write-Host "Installing Olitin VS Code Extension ($($vsixFile.Name))..." -ForegroundColor Cyan
    & code --install-extension $vsixFile.FullName --force
    Write-Host "[OK] VS Code extension installed!" -ForegroundColor Green
}

Write-Host ""
Write-Host "Olitin $Version setup complete! Open a new CMD/PowerShell window and type: olitin" -ForegroundColor Cyan
if (-not $Silent) {
    Read-Host "Press Enter to close"
}
