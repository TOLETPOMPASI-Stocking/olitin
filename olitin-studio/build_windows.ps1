<#
.SYNOPSIS
    Build Olitin Studio natively on Windows (GTK 4 via MSYS2 UCRT64 or MINGW64).
.EXAMPLE
    .\build_windows.ps1
    .\build_windows.ps1 -Bundle
#>
param(
    [switch]$Bundle,
    [switch]$Install,
    [string]$MsysRoot = "C:\msys64",
    [ValidateSet("ucrt64", "mingw64")]
    [string]$Env = "ucrt64"
)

$ErrorActionPreference = "Stop"
$StudioDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Prefix = Join-Path $MsysRoot $Env
$BinDir = Join-Path $Prefix "bin"

if (-not (Test-Path (Join-Path $BinDir "g++.exe"))) {
    Write-Host "[Error] MSYS2 ($Env) g++.exe not found at: $BinDir" -ForegroundColor Red
    Write-Host ""
    Write-Host "1. Install MSYS2 from https://www.msys2.org/" -ForegroundColor Yellow
    Write-Host "2. Open 'MSYS2 UCRT64' terminal and run:" -ForegroundColor Yellow
    Write-Host "   pacman -S --needed mingw-w64-ucrt-x86_64-gcc mingw-w64-ucrt-x86_64-gtk4 mingw-w64-ucrt-x86_64-pkgconf mingw-w64-ucrt-x86_64-cmake" -ForegroundColor Cyan
    exit 1
}

$env:PATH = "$BinDir;$env:PATH"
$env:PKG_CONFIG_PATH = Join-Path $Prefix "lib\pkgconfig"

# Stop any running olitin-studio.exe so ld.exe does not hit Permission denied
Stop-Process -Name "olitin-studio" -Force -ErrorAction SilentlyContinue

$BuildDir = Join-Path $StudioDir "build"
New-Item -ItemType Directory -Force -Path $BuildDir | Out-Null

# 1. Compile Windows .rc icon if ../assets/olitin.ico exists
$ResObj = $null
$IcoPath = Join-Path (Split-Path -Parent $StudioDir) "assets\olitin.ico"
if (Test-Path $IcoPath) {
    Write-Host "[*] Embedding Olitin Windows icon..." -ForegroundColor Cyan
    $ResObj = Join-Path $BuildDir "olitin_studio_res.o"
    Push-Location $StudioDir
    & windres olitin_studio.rc -O coff -o $ResObj
    Pop-Location
}

# 2. Query GTK 4 flags via pkg-config
$CFlags = (& pkg-config --cflags gtk4) -split '\s+' | Where-Object { $_ -ne '' }
$Libs   = (& pkg-config --libs gtk4)   -split '\s+' | Where-Object { $_ -ne '' }

$OutExe = Join-Path $BuildDir "olitin-studio.exe"
Write-Host "[*] Compiling olitin-studio.exe ($Env)..." -ForegroundColor Cyan

$ArgsList = @("-std=c++17", "-O2", "-mwindows", "-Wall", "-Wextra") + $CFlags + @((Join-Path $StudioDir "olitin_studio.cpp"))
if ($ResObj) { $ArgsList += $ResObj }
$ArgsList += $Libs
$ArgsList += @("-o", $OutExe)

& g++ @ArgsList
if ($LASTEXITCODE -ne 0) {
    throw "Compilation failed with exit code $LASTEXITCODE"
}

Copy-Item (Join-Path $StudioDir "olitin_logo.png") (Join-Path $BuildDir "olitin_logo.png") -Force
Copy-Item (Join-Path $StudioDir "olitin_icon_128.png") (Join-Path $BuildDir "olitin_icon_128.png") -Force
Write-Host "[OK] Built: $OutExe" -ForegroundColor Green


# 2b. Optional -Install: sync newly compiled exe to installed Desktop/Start Menu Olitin Studio folder
if ($Install) {
    $ws = New-Object -ComObject WScript.Shell
    $lnk = Get-ChildItem "$env:USERPROFILE\Desktop","C:\Users\Public\Desktop" -Filter "Olitin Studio*.lnk" -ErrorAction SilentlyContinue | Select-Object -First 1
    $targetExe = $null
    if ($lnk) {
        $targetExe = $ws.CreateShortcut($lnk.FullName).TargetPath
    }
    if (-not $targetExe -or -not (Test-Path $targetExe)) {
        foreach ($cand in @("$env:LOCALAPPDATA\Programs\Olitin Studio\olitin-studio.exe", "C:\Program Files\Olitin Studio\olitin-studio.exe")) {
            if (Test-Path $cand) { $targetExe = $cand; break }
        }
    }
    if ($targetExe -and (Test-Path $targetExe)) {
        Copy-Item $OutExe $targetExe -Force
        Write-Host "[OK] Updated installed shortcut target: $targetExe" -ForegroundColor Green
    } else {
        Write-Host "[!] Installed Olitin Studio shortcut not found; run Inno Setup installer first." -ForegroundColor Yellow
    }
}

# 3. Standalone portable bundle (`build\dist-windows\`) with ALL GTK 4 DLLs, loaders, helpers & schemas
if ($Bundle) {
    Write-Host "[*] Creating standalone Windows bundle (no MSYS2 required on target PC)..." -ForegroundColor Cyan
    $DistDir = Join-Path $BuildDir "dist-windows"
    if (Test-Path $DistDir) { Remove-Item $DistDir -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $DistDir | Out-Null

    Copy-Item $OutExe $DistDir
    Copy-Item (Join-Path $StudioDir "olitin_logo.png") $DistDir
    Copy-Item (Join-Path $StudioDir "olitin_icon_128.png") $DistDir
    if (Test-Path $IcoPath) {
        Copy-Item $IcoPath (Join-Path $DistDir "olitin.ico") -Force
    }

    # Helper executables needed by GLib GSubprocess / GTK on Windows
    foreach ($helper in @("gspawn-win64-helper.exe", "gspawn-win64-helper-console.exe", "gdbus.exe")) {
        $hp = Join-Path $BinDir $helper
        if (Test-Path $hp) {
            Copy-Item $hp $DistDir -Force
        }
    }

    # Copy required GLib schemas, icons, GDK-Pixbuf loaders, and fontconfig
    $ShareSrc = Join-Path $Prefix "share"
    $ShareDst = Join-Path $DistDir "share"
    New-Item -ItemType Directory -Force -Path $ShareDst | Out-Null
    foreach ($sub in @("glib-2.0\schemas", "icons\Adwaita", "icons\hicolor")) {
        $srcSub = Join-Path $ShareSrc $sub
        if (Test-Path $srcSub) {
            $dstSub = Join-Path $ShareDst $sub
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dstSub) | Out-Null
            Copy-Item $srcSub $dstSub -Recurse -Force
        }
    }
    foreach ($libSub in @("gdk-pixbuf-2.0", "gio\modules")) {
        $srcLib = Join-Path $Prefix "lib\$libSub"
        if (Test-Path $srcLib) {
            $dstLib = Join-Path $DistDir "lib\$libSub"
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dstLib) | Out-Null
            Copy-Item $srcLib $dstLib -Recurse -Force
        }
    }
    $EtcFonts = Join-Path $Prefix "etc\fonts"
    if (Test-Path $EtcFonts) {
        New-Item -ItemType Directory -Force -Path (Join-Path $DistDir "etc") | Out-Null
        Copy-Item $EtcFonts (Join-Path $DistDir "etc\fonts") -Recurse -Force
    }

    # Collect MSYS2 DLLs for olitin-studio.exe AND all GDK-Pixbuf/GIO loader DLLs (for SVG/PNG icons!)
    $LddBin = Join-Path $MsysRoot "usr\bin\ldd.exe"
    if (Test-Path $LddBin) {
        $targets = @($OutExe)
        $loaderDlls = Get-ChildItem -Path (Join-Path $DistDir "lib") -Filter "*.dll" -Recurse -ErrorAction SilentlyContinue
        if ($loaderDlls) {
            $targets += ($loaderDlls | ForEach-Object { $_.FullName })
        }
        # Also include librsvg if present so symbolic SVG icons always render crisply
        $rsvg = Join-Path $BinDir "librsvg-2-2.dll"
        if (Test-Path $rsvg) {
            Copy-Item $rsvg $DistDir -Force
            $targets += $rsvg
        }

        $copied = @{}
        foreach ($binTarget in $targets) {
            $lddLines = & $LddBin $binTarget 2>$null
            foreach ($line in $lddLines) {
                if ($line -match '=>\s+([^\s]+\.dll)') {
                    $dllPosix = $Matches[1]
                    if ($dllPosix -like "/$Env/*") {
                        $dllWin = Join-Path $MsysRoot ($dllPosix.TrimStart('/') -replace '/', '\')
                        if ((Test-Path $dllWin) -and (-not $copied.ContainsKey($dllWin))) {
                            Copy-Item $dllWin $DistDir -Force
                            $copied[$dllWin] = $true
                        }
                    }
                }
            }
        }
        Write-Host "[OK] Bundled $($copied.Count) runtime DLL(s)." -ForegroundColor Green
    }

    Write-Host "[OK] Standalone folder ready: $DistDir" -ForegroundColor Green
    Write-Host "Next: Open ..\installer\OlitinStudioSetup.iss in Inno Setup and press Ctrl+F9 to build OlitinStudioSetup-0.5.61.exe!" -ForegroundColor Cyan
} else {
    Write-Host "Run now:  & `"$OutExe`"" -ForegroundColor Gray
    Write-Host "Portable: .\build_windows.ps1 -Bundle" -ForegroundColor Gray
}
