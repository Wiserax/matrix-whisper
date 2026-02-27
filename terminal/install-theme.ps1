# Install Matrix theme into Windows Terminal settings
$settingsPath = "$env:LOCALAPPDATA\Packages\Microsoft.WindowsTerminal_8wekyb3d8bbwe\LocalState\settings.json"

if (-not (Test-Path $settingsPath)) {
    Write-Host "  [SKIP] Windows Terminal settings not found" -ForegroundColor Yellow
    Write-Host "         Install Windows Terminal from the Microsoft Store" -ForegroundColor DarkGray
    exit 0
}

$themeFile = Join-Path $PSScriptRoot "matrix-theme.json"
$themeData = Get-Content $themeFile -Raw | ConvertFrom-Json
$json = Get-Content $settingsPath -Raw | ConvertFrom-Json

# Add scheme if not exists
$existing = $json.schemes | Where-Object { $_.name -eq "Matrix" }
if (-not $existing) {
    $json.schemes += $themeData.scheme
    Write-Host "  [OK] Matrix color scheme added" -ForegroundColor Green
} else {
    Write-Host "  [OK] Matrix color scheme already exists" -ForegroundColor DarkGreen
}

# Save
$json | ConvertTo-Json -Depth 10 | Set-Content $settingsPath -Encoding UTF8
Write-Host "  [OK] Windows Terminal updated" -ForegroundColor Green
Write-Host ""
Write-Host "  TIP: Open a new tab to see the Matrix theme!" -ForegroundColor Cyan