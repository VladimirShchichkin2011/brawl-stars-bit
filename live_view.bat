@echo off
cd /d "%~dp0"
echo === Live view: what the model sees in BlueStacks ===
echo Press Q in the preview window to exit.
"%~dp0yolo-env\Scripts\python.exe" -m pip install -q mss
"%~dp0yolo-env\Scripts\python.exe" -u "%~dp0live_view.py" 2>&1
pause
