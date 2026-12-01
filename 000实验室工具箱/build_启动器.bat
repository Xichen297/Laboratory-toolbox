@echo off
chcp 65001 >nul
rem 重新编译 工具箱启动器.exe（使用 Windows 自带 .NET Framework 编译器，无需安装任何东西）
cd /d "%~dp0"
set "CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" set "CSC=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe"
if not exist "%CSC%" (
    echo 未找到 csc.exe，无法编译。
    pause
    exit /b 1
)
"%CSC%" /nologo /codepage:65001 /target:winexe /out:工具箱启动器.exe /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.Web.Extensions.dll toolbox.cs
if errorlevel 1 (
    echo 编译失败，请检查 toolbox.cs。
    pause
    exit /b 1
)
echo 编译完成：工具箱启动器.exe
pause
