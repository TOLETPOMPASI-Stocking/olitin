<#
.SYNOPSIS
    Safely bump Olitin core version files from 0.5.6 to 0.5.61 in Current\.
    Run from Current\:  .\scripts\bump_version_0561.ps1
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
        # Replace exact 0.5.6 (not already 0.5.61)
        $updated = [regex]::Replace($text, '0\.5\.6(?!1)', '0.5.61')
        if ($updated -ne $text) {
            [System.IO.File]::WriteAllText($full, $updated, (New-Object System.Text.UTF8Encoding($false)))
            Write-Host "[OK] Updated $rel -> 0.5.61" -ForegroundColor Green
        } else {
            Write-Host "[--] Already up to date: $rel" -ForegroundColor Gray
        }
    } else {
        Write-Host "[!] Skipped (not found): $rel" -ForegroundColor Yellow
    }
}

# Remove superseded 0.5.6 extension binaries if 0.5.61 replacements are present
$oldVsix = Join-Path $Root "vscode-extension\olitin-vscode-0.5.6.vsix"
$newVsix = Join-Path $Root "vscode-extension\olitin-vscode-0.5.61.vsix"
if ((Test-Path $oldVsix) -and (Test-Path $newVsix)) {
    Remove-Item $oldVsix -Force
    Write-Host "[OK] Removed old vscode-extension\olitin-vscode-0.5.6.vsix" -ForegroundColor Cyan
}

Write-Host ""
Write-Host "All version files bumped to 0.5.61! Verify with: olitin --version" -ForegroundColor Green
