@echo off
cd /d "%~dp0"
"%~dp0yolo-env\Scripts\python.exe" "%~dp0rollback.py"
pause
