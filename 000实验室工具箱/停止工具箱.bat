@echo off
chcp 65001 >nul
rem 实验室工具箱 - 停止工具箱与三个工具的所有服务（按端口和进程特征清理）
cd /d "%~dp0"
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 5176,5173,5174,5175,6173,6174,6175 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }; Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and ($_.CommandLine -match [regex]::Escape('Back-end.py') -or $_.CommandLine -match [regex]::Escape('main.py') -or $_.CommandLine -match [regex]::Escape('backend.main:app')) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
echo 已停止。
timeout /t 2 >nul
