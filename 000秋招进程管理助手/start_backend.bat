@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
  call ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)
call ".venv\Scripts\python.exe" backend\app.py
pause
