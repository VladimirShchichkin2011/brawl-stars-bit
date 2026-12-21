@echo off
chcp 65001 >nul
cd /d "%~dp0"
"%~dp0yolo-env\Scripts\python.exe" fix_upload.py
pause
