param([string]$Message = "chore: checkpoint before update")
git add .
$status = git status --porcelain
if ($status) {
  git commit -m $Message | Out-Null
  Write-Host "[OK] Git checkpoint saved: $Message" -ForegroundColor Green
} else {
  Write-Host "[INFO] No changes to commit." -ForegroundColor Yellow
}
$html = Get-Content .\index.html -Raw -Encoding UTF8
$hasCanvas = $html -match "<canvas"
$hasNav = $html -match "總覽" -and $html -match "K線工作台" -and $html -match "策略回測"
Write-Host ("File size: {0} bytes | Has Canvas: {1} | Has Core Nav: {2}" -f (Get-Item .\index.html).Length, $hasCanvas, $hasNav)
