@echo off
rem 3D-Ansicht als Windows-Version starten (Forward+, wie im Zielbild).
rem Aufruf: eden-3d.cmd [server:port]   – ohne Angabe 127.0.0.1:8000
set SERVER=%1
if "%SERVER%"=="" set SERVER=127.0.0.1:8000
if "%GODOT%"=="" set GODOT=%USERPROFILE%\Desktop\godot-4.7.2-windows-x64\Godot_v4.7.2-stable_win64.exe
start "" "%GODOT%" --path "%~dp0godot" -- --server=%SERVER%
