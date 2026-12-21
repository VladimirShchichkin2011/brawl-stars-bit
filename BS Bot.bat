@echo off
cd /d "%~dp0"
start "" "%~dp0yolo-env\Scripts\pythonw.exe" "%~dp0app_server.py"
