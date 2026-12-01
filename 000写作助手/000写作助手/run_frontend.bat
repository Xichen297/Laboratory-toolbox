@echo off
setlocal
cd /d "%~dp0frontend"
if not defined FRONTEND_PORT set "FRONTEND_PORT=5174"
echo portable service starting
"%~dp0..\_runtime\node\node-v24.16.0-win-x64\npm.cmd" run dev -- --host 0.0.0.0 --port %FRONTEND_PORT%
pause