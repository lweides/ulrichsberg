@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist tool\input.py git submodule update --init
if not exist tool\input.py (
  echo Der Ordner tool ist leer, siehe README.
  pause
  exit /b 1
)
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 tool\input.py
) else (
  python tool\input.py
)
pause
