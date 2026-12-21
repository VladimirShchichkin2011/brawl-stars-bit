"""Откат config.json на предыдущую версию из config_history/.
Каждый запуск - на шаг назад. Текущая версия сохраняется в config_history/undone/."""
import glob
import os
import shutil
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
hist = sorted(glob.glob(os.path.join(ROOT, "config_history", "*.json")))
if not hist:
    print("История пуста, откатывать нечего.")
else:
    undone = os.path.join(ROOT, "config_history", "undone")
    os.makedirs(undone, exist_ok=True)
    cfg = os.path.join(ROOT, "config.json")
    if os.path.exists(cfg):
        shutil.copy(cfg, os.path.join(undone, time.strftime("%Y%m%d_%H%M%S") + ".json"))
    shutil.move(hist[-1], cfg)
    print("config.json откатан к версии", os.path.basename(hist[-1]))
