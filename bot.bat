@echo off
cd /d "%~dp0"
echo === Brawl Stars bot (Shelly) ===
echo Click on BlueStacks to start. F8 = pause/resume, F9 = quit.
"%~dp0yolo-env\Scripts\python.exe" -u "%~dp0bot.py" 2>&1
pause
