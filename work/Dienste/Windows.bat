@echo off
rem Kung Fu Flash 2 MP: Dienste fuer den C128. Doppelklick oeffnet das Menue.
setlocal
cd /d "%~dp0"
set "PY="
py -3 -c "import sys;sys.exit(sys.version_info<(3,9))" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys;sys.exit(sys.version_info<(3,9))" >nul 2>nul && set "PY=python"
if not defined PY goto fehlt
%PY% c128.py %*
if errorlevel 1 if "%~1"=="" pause
exit /b %errorlevel%
:fehlt
echo Python 3.9 oder neuer fehlt.
echo Bitte von https://www.python.org/downloads/ installieren und dann noch einmal starten.
pause
exit /b 1
