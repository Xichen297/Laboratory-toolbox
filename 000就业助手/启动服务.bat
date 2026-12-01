@echo off
chcp 65001 >nul
rem ============================================
rem  就业信息汇总(JobRadar) - 一键启动前端 + 后端
rem  端口修改：编辑同目录 端口配置.ini
rem  后端只在 localhost 运行；前端广播到局域网(WiFi)，手机可访问
rem ============================================
cd /d "%~dp0"

for /f "usebackq tokens=1,2 delims==" %%a in (`findstr /b "FRONTEND_PORT=" 端口配置.ini`) do set "FRONTEND_PORT=%%b"
for /f "usebackq tokens=1,2 delims==" %%a in (`findstr /b "BACKEND_PORT=" 端口配置.ini`) do set "BACKEND_PORT=%%b"
if not defined FRONTEND_PORT set "FRONTEND_PORT=5175"
if not defined BACKEND_PORT set "BACKEND_PORT=6175"

echo.
echo 启动后端服务... http://localhost:%BACKEND_PORT%
start "JobRadar-Backend-%BACKEND_PORT%" /D "%~dp0" cmd /k "set BACKEND_PORT=%BACKEND_PORT% && call run_backend.bat"

echo 启动前端服务（广播到局域网 WiFi）...
start "JobRadar-Frontend-%FRONTEND_PORT%" /D "%~dp0" cmd /k "set FRONTEND_PORT=%FRONTEND_PORT% && set VITE_BACKEND_API=http://127.0.0.1:%BACKEND_PORT% && call run_frontend.bat"

echo.
echo 本机访问： http://localhost:%FRONTEND_PORT%
set "LANIP="
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /i "IPv4"') do if not defined LANIP set "LANIP=%%a"
if defined LANIP set "LANIP=%LANIP: =%"
if defined LANIP echo 手机(WiFi)访问： http://%LANIP%:%FRONTEND_PORT%   （Vite 控制台也会显示 Network 地址）
echo 前后端控制台窗口已分别打开，日志实时可见。
echo 停止服务：双击 停止服务.bat（或启动器里点"一键停止"）。
timeout /t 3 >nul
