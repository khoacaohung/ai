# Quick UTF-8 Setup cho PowerShell
# Copy và paste vào terminal trước khi chạy app

Write-Host "`n🔧 Cấu hình UTF-8 cho terminal..." -ForegroundColor Cyan

# Set code page
chcp 65001 | Out-Null

# Set PowerShell encoding
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

# Set Python encoding
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "I:\AI"

Write-Host "✅ UTF-8 đã được cấu hình!`n" -ForegroundColor Green

Write-Host "Bây giờ bạn có thể chạy:" -ForegroundColor Yellow
Write-Host "  .\venv311\Scripts\Activate.ps1" -ForegroundColor White
Write-Host "  chainlit run app_notes.py --port 8000" -ForegroundColor White
Write-Host ""
