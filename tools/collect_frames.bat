@echo off
chcp 65001 >nul
cd /d "%~dp0"
adb connect 127.0.0.1:5556 >nul 2>&1
"%~dp0yolo-env\Scripts\python.exe" collect_frames.py
pause
