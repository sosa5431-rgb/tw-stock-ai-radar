@echo off
setlocal
set "APP_DIR=%~dp0"
set "URL=http://127.0.0.1:8765/index.html"

where python >nul 2>nul
if errorlevel 1 (
  echo [WARN] Python not found, opening index.html directly.
  start "" "%APP_DIR%index.html"
  exit /b 0
)

start "STOCK RADAR Local Server" /min cmd /c "cd /d ""%APP_DIR%"" && python server.py"
timeout /t 1 /nobreak >nul

set "EDGE64=%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"
set "EDGE86=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
set "CHM64=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
set "CHM86=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"

for %%P in ("%EDGE64%" "%EDGE86%" "%CHM64%" "%CHM86%") do (
  if exist "%%~P" (
    start "" "%%~P" --app="%URL%"
    exit /b 0
  )
)

start "" "%URL%"
exit /b 0