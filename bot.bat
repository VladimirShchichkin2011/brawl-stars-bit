@echo off
cd /d "%~dp0"
echo === Brawl Stars bot ===
set PY="%~dp0yolo-env\Scripts\python.exe"
%PY% -c "import json;print('Now set for: '+json.load(open('config.json'))['brawler'])"
echo Who do you play?  1 = Shelly   2 = Edgar   3 = El Primo   0 = keep (auto in 10 s)
choice /c 0123 /t 10 /d 0 /n
if errorlevel 4 ( %PY% set_brawler.py el_primo & goto run )
if errorlevel 3 ( %PY% set_brawler.py edgar & goto run )
if errorlevel 2 ( %PY% set_brawler.py shelly & goto run )
:run
echo Starting. F8 = pause/resume, F9 = quit. Errors go to crash_log.txt
%PY% -u "%~dp0run_bot.py"
pause
