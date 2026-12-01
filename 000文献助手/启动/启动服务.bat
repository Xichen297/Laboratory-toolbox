@echo off
rem ============================================
rem  ���׹������� - һ�����ǰ�� + ���
rem  �˿��޸ģ��༭ͬĿ¼ �˿�����.ini
rem  ���ֻ�� localhost ���У�ǰ�˹㲥��������(WiFi)���ֻ��ɷ���
rem ============================================
cd /d "%~dp0"

for /f "usebackq tokens=1,2 delims==" %%a in (`findstr /b "FRONTEND_PORT=" �˿�����.ini`) do set "FRONTEND_PORT=%%b"
for /f "usebackq tokens=1,2 delims==" %%a in (`findstr /b "BACKEND_PORT=" �˿�����.ini`) do set "BACKEND_PORT=%%b"
if not defined FRONTEND_PORT set "FRONTEND_PORT=5173"
if not defined BACKEND_PORT set "BACKEND_PORT=6173"

echo.
echo �����˷���... http://localhost:%BACKEND_PORT%
start "LitManage-Backend-%BACKEND_PORT%" /D "%~dp0" cmd /k "set BACKEND_PORT=%BACKEND_PORT% && call run_backend.bat"

echo ���ǰ�˷��񣨹㲥�������� WiFi��...
start "LitManage-Frontend-%FRONTEND_PORT%" /D "%~dp0" cmd /k "set FRONTEND_PORT=%FRONTEND_PORT% && set VITE_BACKEND_API=http://127.0.0.1:%BACKEND_PORT% && call run_frontend.bat"

echo.
echo �������ʣ� http://localhost:%FRONTEND_PORT%
set "LANIP="
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /i "IPv4"') do if not defined LANIP set "LANIP=%%a"
if defined LANIP set "LANIP=%LANIP: =%"
if defined LANIP echo �ֻ�(WiFi)���ʣ� http://%LANIP%:%FRONTEND_PORT%   ��Vite ����̨Ҳ����ʾ Network ��ַ��
echo ǰ��˿���̨�����ѷֱ�򿪣���־ʵʱ�ɼ���
echo ֹͣ����˫�� ֹͣ����.bat������������"һ��ֹͣ"����
timeout /t 3 >/dev/null
