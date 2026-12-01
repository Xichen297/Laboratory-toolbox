@echo off
chcp 65001 >nul
rem 实验室工具箱 - 一键启动：自动拉起 tools.js 里的所有工具 + 工具箱页面 + 打开浏览器
cd /d "%~dp0"
if exist 工具箱启动器.exe (
    start "" 工具箱启动器.exe
) else (
    echo 未找到 工具箱启动器.exe，请先双击 build_启动器.bat 编译。
    start "" index.html
    pause
)
