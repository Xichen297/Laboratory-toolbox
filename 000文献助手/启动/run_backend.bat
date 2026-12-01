@echo off
setlocal
set "PYTHONPATH=%~dp0;%~dp0backend;%PYTHONPATH%"
cd /d "%~dp0"
if not defined BACKEND_PORT set "BACKEND_PORT=6173"
echo portable service starting
"%~dp0..\_runtime\python\python.exe" Back-end.py
pause