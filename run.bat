@echo off
setlocal
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
%PY% -c "import PyQt5.QtCore" >nul 2>&1
if errorlevel 1 %PY% -m pip install -r requirements.txt
if errorlevel 1 goto :failed
%PY% SmartHome.py
if errorlevel 1 goto :failed
exit /b 0
:failed
echo Could not start. Install Python 3 and run the two commands in README.md.
pause
exit /b 1
