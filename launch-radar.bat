@echo off
setlocal
set "APP_HTML=%~dp0index.html"
if not exist "%APP_HTML%" (
  echo [ERROR] index.html not found: %APP_HTML%
  pause
  exit /b 1
)

set "EDGE64=%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"
set "EDGE86=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
set "CHM64=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
set "CHM86=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"

for %%P in ("%EDGE64%" "%EDGE86%" "%CHM64%" "%CHM86%") do (
  if exist "%%~P" (
    start "" "%%~P" --app="file:///%APP_HTML:\=/%"
    exit /b 0
  )
)

start "" "%APP_HTML%"
exit /b 0