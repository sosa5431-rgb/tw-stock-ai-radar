@echo off
setlocal
for /f "tokens=5" %%P in ('netstat -ano ^| findstr ":8765 " ^| findstr "LISTENING"') do (
  taskkill /PID %%P /F >nul 2>nul
)
echo [OK] Stopped local server on port 8765 (if running).