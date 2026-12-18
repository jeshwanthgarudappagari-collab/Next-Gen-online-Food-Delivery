@echo off
setlocal
set "ROOT_DIR=%~dp0"

curl.exe -sf http://127.0.0.1:5000/api/health >nul 2>&1
if errorlevel 1 (
    echo Starting CloudBite server...
    start "CloudBite Server" /D "%ROOT_DIR%backend" "%ROOT_DIR%backend\.venv\Scripts\python.exe" run.py
    timeout /t 3 /nobreak >nul
)

echo Opening CloudBite in your browser...
start "" "http://127.0.0.1:5000/"
endlocal
