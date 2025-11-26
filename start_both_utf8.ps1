# Script khoi dong ca API Server va Chainlit voi UTF-8 encoding
# Giai quyet van de hien thi tieng Viet trong PowerShell

Write-Host "Configuring UTF-8 encoding..." -ForegroundColor Cyan

# Set console code page to UTF-8 (65001)
chcp 65001 | Out-Null

# Ensure PowerShell passes UTF-8 to child processes
[Console]::InputEncoding = [System.Text.Encoding]::UTF8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

# Set environment variables for Python
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"

# Make sure sitecustomize.py loads for every Python process
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not [string]::IsNullOrWhiteSpace($env:PYTHONPATH)) {
    if ($env:PYTHONPATH -notlike "*$repoRoot*") {
        $env:PYTHONPATH = "$repoRoot;$env:PYTHONPATH"
    }
} else {
    $env:PYTHONPATH = $repoRoot
}

$activateScript = Join-Path $repoRoot "venv311\Scripts\Activate.ps1"

function Stop-PortProcess {
    param(
        [int]$Port
    )

    $portCheck = netstat -ano | findstr ":$Port" | findstr LISTENING
    if ($portCheck) {
        $pid = ($portCheck -split '\s+')[-1]
        try {
            Write-Host "Port $Port in use (PID $pid). Stopping..." -ForegroundColor Yellow
            Stop-Process -Id $pid -Force -ErrorAction Stop
            Start-Sleep -Seconds 2
            Write-Host "Stopped process on port $Port." -ForegroundColor Green
        } catch {
            Write-Host "Unable to stop PID $pid on port $Port. Please stop manually." -ForegroundColor Red
            throw
        }
    }
}

Write-Host "UTF-8 encoding configured." -ForegroundColor Green
Write-Host ""

# Ensure ports are free before starting servers
Stop-PortProcess -Port 8000
Stop-PortProcess -Port 8001

# Activate virtual environment for current session (Chainlit)
Write-Host "Activating virtual environment..." -ForegroundColor Cyan
& $activateScript

Write-Host "Virtual environment activated." -ForegroundColor Green
Write-Host ""

Write-Host "Starting both servers..." -ForegroundColor Cyan
Write-Host "   API Server: http://localhost:8001" -ForegroundColor Yellow
Write-Host "   Chainlit UI: http://localhost:8000" -ForegroundColor Yellow
Write-Host "   Press Ctrl+C to stop all." -ForegroundColor Yellow
Write-Host ""

# Start API Server in background job
Write-Host "Starting API Server (port 8001)..." -ForegroundColor Green
$apiJob = Start-Job -ScriptBlock {
    param($repoRootValue, $activatePath)
    Set-Location $repoRootValue
    & $activatePath
    $env:PYTHONIOENCODING = "utf-8"
    $env:PYTHONUTF8 = "1"
    if (-not [string]::IsNullOrWhiteSpace($env:PYTHONPATH)) {
        if ($env:PYTHONPATH -notlike "*$repoRootValue*") {
            $env:PYTHONPATH = "$repoRootValue;$env:PYTHONPATH"
        }
    } else {
        $env:PYTHONPATH = $repoRootValue
    }
    python api_server.py
} -ArgumentList $repoRoot, $activateScript

# Wait a bit for API to start
Start-Sleep -Seconds 3

# Start Chainlit in foreground
Write-Host "Starting Chainlit UI (port 8000)..." -ForegroundColor Green
Write-Host ""

try {
    chainlit run app_notes.py --port 8000
} finally {
    Write-Host ""
    Write-Host "Stopping API Server..." -ForegroundColor Yellow
    if ($apiJob) {
        Stop-Job -Job $apiJob -ErrorAction SilentlyContinue
        Remove-Job -Job $apiJob -ErrorAction SilentlyContinue
    }
    Write-Host "All servers stopped." -ForegroundColor Green
}
