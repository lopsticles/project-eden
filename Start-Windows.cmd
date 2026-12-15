@echo off
setlocal
cd /d "%~dp0"
if exist .venv\Scripts\eden.exe goto start
py -3 -m venv .venv || goto error
.venv\Scripts\python.exe -m pip install -e ".[server]" || goto error
:start
.venv\Scripts\eden.exe start || goto error
exit /b 0
:error
echo Bitte Python 3.11 oder neuer mit Python-Launcher installieren und die Internetverbindung pruefen.
pause
exit /b 1
