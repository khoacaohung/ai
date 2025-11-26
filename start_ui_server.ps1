# start_ui_server.ps1
# Script to run Chainlit UI Server

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Starting Chainlit UI (Frontend)" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Activate virtual environment if exists
if (Test-Path ".\venv311\Scripts\Activate.ps1") {
    Write-Host "Activating virtual environment..." -ForegroundColor Yellow
    & .\venv311\Scripts\Activate.ps1
}

# Set UTF-8 encoding
$env:PYTHONIOENCODING = "utf-8"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

Write-Host "UI will run on: http://localhost:8001" -ForegroundColor Cyan
Write-Host "WARNING: Make sure API server is running on port 8000!" -ForegroundColor Yellow
Write-Host ""
Write-Host "Press Ctrl+C to stop the server" -ForegroundColor Yellow
Write-Host ""

# Run Chainlit UI
chainlit run ui_chainlit.py --port 8001

