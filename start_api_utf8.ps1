# Script khởi động API Server với UTF-8 encoding
# Giải quyết vấn đề hiển thị tiếng Việt trong PowerShell

Write-Host "🔧 Đang cấu hình UTF-8 encoding..." -ForegroundColor Cyan

# Set console code page to UTF-8 (65001)
chcp 65001 | Out-Null

# Set PowerShell output encoding
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

# Set environment variable for Python
$env:PYTHONIOENCODING = "utf-8"

Write-Host "✅ UTF-8 encoding đã được cấu hình" -ForegroundColor Green
Write-Host ""

# Activate virtual environment
Write-Host "🔧 Đang kích hoạt virtual environment..." -ForegroundColor Cyan
& .\venv311\Scripts\Activate.ps1

Write-Host "✅ Virtual environment đã kích hoạt" -ForegroundColor Green
Write-Host ""

# Start API Server
Write-Host "🚀 Đang khởi động API Server trên cổng 8001..." -ForegroundColor Cyan
Write-Host "   Nhấn Ctrl+C để dừng server" -ForegroundColor Yellow
Write-Host ""

python api_server.py
