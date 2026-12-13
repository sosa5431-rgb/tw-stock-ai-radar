@echo off
cd /d "%~dp0"
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 8765 -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"
start "TW-Stock-Radar-Server" /min python server.py
powershell -NoProfile -Command "for($i=0;$i -lt 25;$i++){ try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8765/index.html' -UseBasicParsing -TimeoutSec 1; if($r.StatusCode -eq 200){ break } } catch {}; Start-Sleep -Milliseconds 300 }"
start "" msedge --app="http://127.0.0.1:8765/index.html" --disable-gpu