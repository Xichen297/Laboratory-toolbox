@echo off
setlocal
cd /d "%~dp0Front-end"
if not defined FRONTEND_PORT set "FRONTEND_PORT=5173"
if not defined VITE_BACKEND_API set "VITE_BACKEND_API=http://127.0.0.1:%BACKEND_PORT%"
echo portable service starting
"%~dp0..\_runtime\node\node-v24.16.0-win-x64\npm.cmd" run dev -- --host 0.0.0.0 --port %FRONTEND_PORT%
pause