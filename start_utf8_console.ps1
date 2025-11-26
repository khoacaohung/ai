# Fix UTF-8 encoding cho cả Python và PowerShell Console
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

# Fix PowerShell console encoding
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
[Console]::InputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

# Thay đổi font console (nếu cần - tùy chọn)
# [Console]::OutputEncoding = [System.Text.Encoding]::UTF8

Write-Host "🔧 [UTF-8] Environment configured:" -ForegroundColor Cyan
Write-Host "   PYTHONUTF8 = $env:PYTHONUTF8" -ForegroundColor Green
Write-Host "   Console Encoding = $([Console]::OutputEncoding.EncodingName)" -ForegroundColor Green
Write-Host ""

# Chạy Chainlit
Write-Host "🚀 Starting Chainlit with UTF-8 support..." -ForegroundColor Yellow
chainlit run app_notes.py -w
