$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Write-Host "Starting GRC360 Backend (http://127.0.0.1:8000) & Frontend (http://127.0.0.1:5173)..." -ForegroundColor Yellow

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root\backend'; python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root\frontend'; npm run dev"
