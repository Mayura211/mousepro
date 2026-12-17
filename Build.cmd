@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3.12 -m venv .venv 2>nul || py -3.11 -m venv .venv 2>nul || py -3 -m venv .venv || python -m venv .venv || goto fail
)
call .venv\Scripts\activate.bat
set "OFFLINE="
if exist vendor\wheels set "OFFLINE=--no-index --find-links vendor\wheels"
python -m pip install %OFFLINE% -r requirements.txt pyinstaller || python -m pip install -r requirements.txt pyinstaller || goto fail
python -m unittest -v || goto fail
python mousepro.py --smoke || goto fail
python -m PyInstaller -y --clean --onefile --windowed --collect-all pycaw --hidden-import pystray._win32 --hidden-import win32com.client --name MousePro mousepro.py || goto fail
echo Ready: dist\MousePro.exe
exit /b 0
:fail
if not defined CI pause
exit /b 1
