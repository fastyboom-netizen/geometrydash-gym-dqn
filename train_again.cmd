@echo off
cd /d "%~dp0"
set "DASH_NODE=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe"
if exist "%DASH_NODE%" ("%DASH_NODE%" backend/train.mjs 60000) else (node backend/train.mjs 60000)
if exist "%DASH_NODE%" ("%DASH_NODE%" backend/train.mjs 4000 --resume) else (node backend/train.mjs 4000 --resume)
set "DASH_PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%DASH_PY%" ("%DASH_PY%" update_dashboard.py) else (py -3 update_dashboard.py)
pause
