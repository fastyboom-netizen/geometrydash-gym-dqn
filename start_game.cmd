@echo off
cd /d "%~dp0"
set "DASH_PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%DASH_PY%" ("%DASH_PY%" start.py) else (py -3 start.py)
if errorlevel 1 pause
