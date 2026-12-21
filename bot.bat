@echo off
cd /d "%~dp0"
echo === Brawl Stars bot ===
echo Starts by itself and brings BlueStacks to the front. F8 = pause/resume, F9 = quit.
"%~dp0yolo-env\Scripts\python.exe" -m pip install -q rapidocr_onnxruntime 2>nul
"%~dp0yolo-env\Scripts\python.exe" -u "%~dp0bot.py" 2>&1
pause
