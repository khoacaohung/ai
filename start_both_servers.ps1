# start_both_servers.ps1
# Script de chay ca 2 servers (Backend + Frontend) trong 2 terminal rieng

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Starting Both Servers" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Start API Server in new terminal
Write-Host "1. Starting API Server (Backend) on port 8000..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-File", ".\start_api_server.ps1"

# Wait 5 seconds for API server to start
Write-Host "Waiting 5 seconds for API server to start..." -ForegroundColor Yellow
Start-Sleep -Seconds 5

# Start UI Server in new terminal
Write-Host "2. Starting UI Server (Frontend) on port 8001..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-File", ".\start_ui_server.ps1"

Write-Host ""
Write-Host "Both servers are starting!" -ForegroundColor Green
Write-Host ""
Write-Host "API Server: http://localhost:8000" -ForegroundColor Cyan
Write-Host "UI Server: http://localhost:8001" -ForegroundColor Cyan
Write-Host ""
Write-Host "Open http://localhost:8001 in your browser" -ForegroundColor Green
Write-Host ""

