@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\ready (
  where py >nul 2>nul || (echo Chua co Python. Cai tu https://www.python.org/downloads/ roi chay lai. & pause & exit /b 1)
  py -3 -m venv .venv || (pause & exit /b 1)
  .venv\Scripts\python -m pip install -q -r requirements.txt || (pause & exit /b 1)
  echo ok> .venv\ready
)
.venv\Scripts\python agent.py %*
pause
