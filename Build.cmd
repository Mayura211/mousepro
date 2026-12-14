@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3 -m venv .venv || python -m venv .venv || goto fail
)
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt pyinstaller || goto fail
python -m unittest -v || goto fail
python mousepro.py --smoke || goto fail
python -m PyInstaller -y --clean --onefile --windowed --collect-all pycaw --hidden-import pystray._win32 --name MousePro mousepro.py || goto fail
echo Ready: dist\MousePro.exe
exit /b 0
:fail
if not defined CI pause
exit /b 1
