# EduGenie - Start Server Script
# Double-click or run in PowerShell to start the server

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  EduGenie - AI Learning Assistant" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  Server: http://127.0.0.1:8000" -ForegroundColor Green
Write-Host "  Press Ctrl+C to stop" -ForegroundColor Yellow
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

Start-Sleep -Seconds 1
Start-Process "http://127.0.0.1:8000"

.\.venv\Scripts\uvicorn.exe main:app --host 127.0.0.1 --port 8000 --reload
