@echo off
setlocal
cd /d "%~dp0"
if not exist "frontend\dist\index.html" exit /b 1
set APP_ENV=development
set ENABLE_MOCK=true
set "PYTHON=python"
if exist ".runtime\python.exe" set "PYTHON=.runtime\python.exe"
"%PYTHON%" -m uvicorn backend.main:app --host 127.0.0.1 --port 8765 --no-proxy-headers --ws-max-size 4096 --no-access-log
