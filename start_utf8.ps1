# Script khoi dong Chainlit voi UTF-8 encoding
# Giai quyet van de hien thi tieng Viet trong PowerShell

Write-Host "Setting up UTF-8 encoding..." -ForegroundColor Cyan

# Set console code page to UTF-8 (65001)
chcp 65001 | Out-Null

# Set PowerShell input/output encodings so child processes inherit UTF-8
[Console]::InputEncoding = [System.Text.Encoding]::UTF8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

# Set environment variables for Python (propagate to any reload subprocess)
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"

# Ensure Python loads sitecustomize.py (enforces UTF-8 inside the interpreter)
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not [string]::IsNullOrWhiteSpace($env:PYTHONPATH)) {
    if ($env:PYTHONPATH -notlike "*$repoRoot*") {
        $env:PYTHONPATH = "$repoRoot;$env:PYTHONPATH"
    }
} else {
    $env:PYTHONPATH = $repoRoot
}

Write-Host "UTF-8 encoding configured successfully" -ForegroundColor Green
Write-Host ""

# Check if port 8000 is already in use
Write-Host "Checking port 8000..." -ForegroundColor Cyan
$portCheck = netstat -ano | findstr :8000 | findstr LISTENING
if ($portCheck) {
    Write-Host "Port 8000 is in use. Stopping old process..." -ForegroundColor Yellow
    $pid = ($portCheck -split '\s+')[-1]
    try {
        Stop-Process -Id $pid -Force -ErrorAction Stop
        Start-Sleep -Seconds 2
        Write-Host "Stopped old process (PID: $pid)" -ForegroundColor Green
    } catch {
        Write-Host "Cannot stop process $pid. Please stop it manually." -ForegroundColor Red
        exit 1
    }
}

# Activate virtual environment
Write-Host "Activating virtual environment..." -ForegroundColor Cyan
& .\venv311\Scripts\Activate.ps1

Write-Host "Virtual environment activated" -ForegroundColor Green
Write-Host ""

# Start Chainlit
Write-Host "Starting Chainlit on port 8000..." -ForegroundColor Cyan
Write-Host "Press Ctrl+C to stop the server" -ForegroundColor Yellow
Write-Host ""

chainlit run app_notes.py --port 8000

