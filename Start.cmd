@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3 -m venv .venv || python -m venv .venv || goto fail
)
if not exist .venv\ready (
  .venv\Scripts\python -m pip install -r requirements.txt || goto fail
  echo ok>.venv\ready
)
.venv\Scripts\python mousepro.py || goto fail
exit /b 0
:fail
echo Check Python 3.11 or 3.12 and internet access.
pause
exit /b 1
