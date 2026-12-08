@echo off
cd /d "%~dp0"
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 8765 -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"
start "" /min pythonw server.py
timeout /t 1 /nobreak >nul
start "" msedge --app="http://127.0.0.1:8765/index.html"