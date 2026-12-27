@echo off
setlocal
cd /d "%~dp0"
.runtime\python.exe -m backend.host --public
