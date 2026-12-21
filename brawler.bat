@echo off
cd /d "%~dp0"
echo === Choose brawler for the bot ===
"%~dp0yolo-env\Scripts\python.exe" "%~dp0set_brawler.py" %1
pause
