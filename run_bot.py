"""Запуск бота с записью любой ошибки в crash_log.txt (даже если упадёт ещё до старта)."""
import os
import subprocess
import sys
import time
import traceback

ROOT = os.path.dirname(os.path.abspath(__file__))
CRASH = os.path.join(ROOT, "crash_log.txt")


def note(msg):
    print(msg, flush=True)
    with open(CRASH, "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + msg + "\n")


open(CRASH, "w").close()
note(f"run_bot: старт, Python {sys.version.split()[0]}")
try:
    try:
        import rapidocr_onnxruntime  # noqa: F401
    except ImportError:
        note("ставлю rapidocr_onnxruntime (чтение места в матче)...")
        subprocess.call([sys.executable, "-m", "pip", "install", "-q", "rapidocr_onnxruntime"])
    note("импорт бота...")
    sys.path.insert(0, ROOT)
    import bot
    note("бот загружен, запускаю")
    bot.main()
    note("бот завершился нормально")
except SystemExit:
    raise
except BaseException:
    tb = traceback.format_exc()
    note("ОШИБКА:\n" + tb)
finally:
    try:
        import bot as _b
        for k in _b.SC.values():
            _b._send(k, True)          # на всякий случай отпускаем все клавиши
    except Exception:
        pass
