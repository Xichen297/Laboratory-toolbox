@echo off
setlocal
set "PYTHONPATH=%~dp0;%~dp0backend;%PYTHONPATH%"
cd /d "%~dp0backend"
if not defined BACKEND_PORT set "BACKEND_PORT=6174"
echo portable service starting
"%~dp0..\_runtime\python\python.exe" main.py
pause