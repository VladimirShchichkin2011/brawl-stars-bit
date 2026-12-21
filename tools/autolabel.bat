@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist to_label "%~dp0yolo-env\Scripts\python.exe" select_frames.py 3
"%~dp0yolo-env\Scripts\python.exe" autolabel.py
pause
