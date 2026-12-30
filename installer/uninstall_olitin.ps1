param(
    [switch]$Silent
)

$OlitinRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Write-Host "=== Uninstalling Olitin 0.5.1 Integration ===" -ForegroundColor Yellow

# 1. Remove from User PATH
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($userPath) {
    $parts = $userPath -split ";" | Where-Object { $_ -and $_.Trim() -ne "" -and ($_.TrimEnd("\") -ine $OlitinRoot.TrimEnd("\")) }
    [Environment]::SetEnvironmentVariable("Path", ($parts -join ";"), "User")
    Write-Host "[OK] Removed from User PATH." -ForegroundColor Green
}

# 2. Remove registry associations
$classesRoot = "HKCU:\Software\Classes"
foreach ($key in @("Olitin.SourceFile", ".oli", ".olitin")) {
    $full = Join-Path $classesRoot $key
    if (Test-Path $full) {
        Remove-Item -Path $full -Recurse -Force -ErrorAction SilentlyContinue
    }
}
Write-Host "[OK] Removed .oli and .olitin file associations." -ForegroundColor Green

# 3. Remove Start Menu shortcut
$startMenu = Join-Path ([Environment]::GetFolderPath("Programs")) "Olitin"
if (Test-Path $startMenu) {
    Remove-Item -Path $startMenu -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host "[OK] Removed Start Menu shortcut." -ForegroundColor Green
}

# 4. Refresh Explorer
try {
    $sig = @"
    [DllImport("shell32.dll", CharSet = CharSet.Auto, SetLastError = true)]
    public static extern void SHChangeNotify(int wEventId, uint uFlags, IntPtr dwItem1, IntPtr dwItem2);
"@
    $winApi = Add-Type -MemberDefinition $sig -Name "OlitinShellRefreshUn" -Namespace "Olitin" -PassThru
    $winApi::SHChangeNotify(0x08000000, 0x0000, [IntPtr]::Zero, [IntPtr]::Zero)
} catch {}

Write-Host "Uninstall complete." -ForegroundColor Cyan
if (-not $Silent) {
    Read-Host "Press Enter to close"
}
