@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if %errorlevel% EQU 0 (
  start "UM6P - Serveur local" cmd /k "py -m http.server 8765 --bind 127.0.0.1"
) else (
  where python >nul 2>&1
  if errorlevel 1 (
    echo Python 3 est requis. Installez Python puis relancez ce fichier.
    pause
    exit /b 1
  )
  start "UM6P - Serveur local" cmd /k "python -m http.server 8765 --bind 127.0.0.1"
)
timeout /t 2 /nobreak >nul
start "" "http://localhost:8765/index.html"
endlocal
