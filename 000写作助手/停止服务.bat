@echo off
rem 论文写作助手 - 停止前端与后端服务
cd /d "%~dp0"

for /f "usebackq tokens=1,2 delims==" %%a in (`findstr /b "FRONTEND_PORT=" 端口配置.ini`) do set "FRONTEND_PORT=%%b"
for /f "usebackq tokens=1,2 delims==" %%a in (`findstr /b "BACKEND_PORT=" 端口配置.ini`) do set "BACKEND_PORT=%%b"
if not defined FRONTEND_PORT set "FRONTEND_PORT=5174"
if not defined BACKEND_PORT set "BACKEND_PORT=6174"

echo 停止前端 %FRONTEND_PORT% / 后端 %BACKEND_PORT% 的服务...
taskkill /FI "WINDOWTITLE eq AI-Paper-Frontend-%FRONTEND_PORT%*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq AI-Paper-Backend-%BACKEND_PORT%*" /T /F >nul 2>&1

rem 保险：结束占用这两个端口的监听进程（node / uvicorn / flask）
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort %FRONTEND_PORT%,%BACKEND_PORT% -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"

echo 已停止。
timeout /t 2 >nul
