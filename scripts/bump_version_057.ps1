<#
.SYNOPSIS
    Safely bump Olitin repository version files (0.5.6 / 0.5.61 -> 0.5.7) and clean old extension binaries.
    Run from Current\:  .\scripts\bump_version_057.ps1
#>
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)

$targets = @(
    "src\olitin\__init__.py",
    "pyproject.toml",
    "installer\OlitinSetup.iss",
    "installer\install.sh",
    "README.md"
)

foreach ($rel in $targets) {
    $full = Join-Path $Root $rel
    if (Test-Path $full) {
        $text = Get-Content -Path $full -Raw -Encoding UTF8
        $updated = [regex]::Replace($text, '0\.5\.61|0\.5\.6(?!\d)', '0.5.7')
        if ($updated -ne $text) {
            [System.IO.File]::WriteAllText($full, $updated, (New-Object System.Text.UTF8Encoding($false)))
            Write-Host "[OK] Updated $rel -> 0.5.7" -ForegroundColor Green
        } else {
            Write-Host "[--] Already 0.5.7: $rel" -ForegroundColor Gray
        }
    } else {
        Write-Host "[!] Skipped (not found): $rel" -ForegroundColor Yellow
    }
}

# Remove superseded 0.5.6 / 0.5.61 extension artifacts if 0.5.7 replacements exist
foreach ($pair in @(
    @("vscode-extension\olitin-vscode-0.5.6.vsix",  "vscode-extension\olitin-vscode-0.5.7.vsix"),
    @("vscode-extension\olitin-vscode-0.5.61.vsix", "vscode-extension\olitin-vscode-0.5.7.vsix"),
    @("acode-plugin\olitin-acode-0.5.6.zip",        "acode-plugin\olitin-acode-0.5.7.zip"),
    @("acode-plugin\olitin-acode-0.5.61.zip",       "acode-plugin\olitin-acode-0.5.7.zip")
)) {
    $oldP = Join-Path $Root $pair[0]
    $newP = Join-Path $Root $pair[1]
    if ((Test-Path $oldP) -and (Test-Path $newP)) {
        Remove-Item $oldP -Force
        Write-Host "[OK] Removed old $($pair[0])" -ForegroundColor Cyan
    }
}

Write-Host ""
Write-Host "All version files bumped to 0.5.7! Verify with: olitin --version" -ForegroundColor Green
