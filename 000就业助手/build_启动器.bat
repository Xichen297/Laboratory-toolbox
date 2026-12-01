@echo off
chcp 65001 >nul
rem 重新编译 就业信息汇总启动器.exe（使用 Windows 自带 .NET Framework 编译器，无需安装任何东西）
cd /d "%~dp0"
set "CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" set "CSC=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe"
if not exist "%CSC%" (
    echo 未找到 csc.exe，无法编译。
    pause
    exit /b 1
)
"%CSC%" /nologo /codepage:65001 /target:winexe /out:launcher_tmp.exe /r:System.Windows.Forms.dll /r:System.Drawing.dll launcher.cs
if errorlevel 1 (
    echo 编译失败，请检查 launcher.cs。
    pause
    exit /b 1
)
if exist 就业信息汇总启动器.exe del 就业信息汇总启动器.exe
ren launcher_tmp.exe 就业信息汇总启动器.exe
echo 编译完成：就业信息汇总启动器.exe
pause
