@echo off
setlocal
set "PYTHONPATH=%~dp0;%~dp0backend;%PYTHONPATH%"
cd /d "%~dp0"
if not defined BACKEND_PORT set "BACKEND_PORT=6175"
echo portable service starting
"%~dp0..\_runtime\python\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port %BACKEND_PORT%
pause