@echo off
chcp 65001 >nul
cd /d "%~dp0"
set LOG=%~dp0setup_log.txt
echo ==== setup %date% %time% ==== > "%LOG%"
set PY312=%LOCALAPPDATA%\Programs\Python\Python312\python.exe

echo [1/7] Ставлю Python 3.12...
if exist "%PY312%" (
  echo Python 3.12 уже установлен >> "%LOG%"
) else (
  echo Скачиваю python-3.12.10-amd64.exe с python.org ^(около 26 МБ^)...
  powershell -NoProfile -Command "Invoke-WebRequest -UseBasicParsing https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe -OutFile $env:TEMP\python-3.12.10-amd64.exe" >> "%LOG%" 2>&1
  echo Устанавливаю ^(без окон, 1-2 минуты^)...
  start /wait "" "%TEMP%\python-3.12.10-amd64.exe" /quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_test=0
)
"%PY312%" -c "import sys; print('PY312:', sys.version)" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo PY312_INSTALL_FAILED >> "%LOG%"
  echo Не получилось установить Python 3.12. Напиши Claude.
  pause
  exit /b 1
)

echo [2/7] Убираю Python 3.10 из PATH ^(копия старого PATH: path_backup_user.txt^)...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0fix_path.ps1" >> "%LOG%" 2>&1

echo [3/7] Пересоздаю окружение yolo-env на Python 3.12...
"%PY312%" -m venv --clear yolo-env >> "%LOG%" 2>&1
set PY=%~dp0yolo-env\Scripts\python.exe
"%PY%" -m pip --version >> "%LOG%" 2>&1
if errorlevel 1 echo PIP_FAILED >> "%LOG%"

echo [4/7] Ставлю ultralytics, adbutils, pillow (несколько минут, окно не закрывай)...
"%PY%" -m pip install --upgrade pip >> "%LOG%" 2>&1
"%PY%" -m pip install ultralytics adbutils pillow >> "%LOG%" 2>&1
if errorlevel 1 echo PIP_INSTALL_FAILED >> "%LOG%"

echo [5/7] Подключаюсь к BlueStacks...
adb connect 127.0.0.1:5555 >> "%LOG%" 2>&1
adb devices >> "%LOG%" 2>&1

echo [6/7] Делаю скриншот игры...
"%PY%" test_adb.py >> "%LOG%" 2>&1
if errorlevel 1 echo ADB_TEST_FAILED >> "%LOG%"

echo [7/7] Проверяю YOLO...
"%PY%" -c "from ultralytics import YOLO; r=YOLO('yolo11n.pt').predict('https://ultralytics.com/images/bus.jpg', verbose=False)[0]; print('YOLO OK, объектов найдено:', len(r.boxes)); import torch; print('CUDA:', torch.cuda.is_available())" >> "%LOG%" 2>&1
if errorlevel 1 echo YOLO_TEST_FAILED >> "%LOG%"

echo ==== done ==== >> "%LOG%"
echo Готово. Подробности в setup_log.txt
pause
