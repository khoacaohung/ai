# Start API server in background
$serverJob = Start-Job -ScriptBlock {
    Set-Location "I:\AI"
    & ".\venv311\Scripts\python.exe" api_server.py
}

# Wait for server to start
Write-Host "⏳ Đợi API server khởi động..."
Start-Sleep -Seconds 5

# Run test
Write-Host "`n🧪 Chạy test...`n"
& ".\venv311\Scripts\python.exe" test_api_chat.py

# Stop server
Write-Host "`n🛑 Dừng API server..."
Stop-Job -Job $serverJob
Remove-Job -Job $serverJob
