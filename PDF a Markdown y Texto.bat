@echo off
cd /d "%~dp0"
REM pythonw abre la ventana sin consola negra de fondo
start "" pythonw main.py
if errorlevel 1 python main.py
