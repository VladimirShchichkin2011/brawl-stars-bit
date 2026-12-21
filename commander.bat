@echo off
cd /d "%~dp0"
echo === LLM commander (OpenWebUI on DGX) ===
echo Run bot.bat in another window. Ctrl+C here = stop commander.
"%~dp0yolo-env\Scripts\python.exe" -u "%~dp0commander.py" 2>&1
pause
