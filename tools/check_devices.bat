@echo off
chcp 65001 >nul
cd /d "%~dp0"
adb connect 127.0.0.1:5556
"%~dp0yolo-env\Scripts\python.exe" check_devices.py > check_log.txt 2>&1
type check_log.txt
pause
