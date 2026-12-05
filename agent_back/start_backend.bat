@echo off
REM ============================================================
REM  XianWu backend one-click (re)start
REM  - kills any process listening on port 8000
REM  - starts uvicorn on 0.0.0.0:8000 (ngrok / LAN / phone ready)
REM  - runs a health check and prints the result
REM ============================================================
cd /d %~dp0

echo [1/3] Killing existing process on port 8000 ...
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":8000 " ^| findstr "LISTENING"') do taskkill /PID %%p /F >nul 2>&1

echo [2/3] Starting uvicorn on 0.0.0.0:8000 ...
start "xianwu-backend" .venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000

echo [3/3] Health check in 3s ...
timeout /t 3 /nobreak >nul
curl -s -o nul -w "health http://127.0.0.1:8000 -> %%{http_code}\n" "http://127.0.0.1:8000/api/v1/items?page_size=1"
curl -s -o nul -w "health via ngrok        -> %%{http_code}\n" --max-time 15 "https://silica-pushover-rudder.ngrok-free.dev/api/v1/items?page_size=1" -H "ngrok-skip-browser-warning: true"

echo.
echo Done. Keep the "xianwu-backend" window open while demoing.
pause
