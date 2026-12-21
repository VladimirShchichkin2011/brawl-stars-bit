@echo off
chcp 65001 >nul
cd /d "%~dp0"
"%~dp0yolo-env\Scripts\python.exe" select_frames.py 3
pause
