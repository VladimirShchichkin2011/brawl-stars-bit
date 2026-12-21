@echo off
cd /d "%~dp0"
echo === YOLO training for Brawl Stars ===
echo Do not close this window until you see DONE.
"%~dp0yolo-env\Scripts\python.exe" -m pip install -q pyyaml
echo.
"%~dp0yolo-env\Scripts\python.exe" -u "%~dp0train.py"
echo.
echo Logs: train_log.txt and train_full_log.txt
pause
