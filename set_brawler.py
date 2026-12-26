"""Выбор бойца: копирует presets/<боец>.json в config.json (режим и личные настройки сохраняются).
Бот перечитывает config.json на лету - перезапускать его не нужно.
Запуск: brawler.bat (покажет список) или  python set_brawler.py shelly"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
KEEP = ("mode", "auto_menus", "max_matches", "debug_shots", "preview_w", "follow_ally", "brain", "brain_control_every", "hp_flee")   # это не трогаем
NAMES = {"shelly": "Шелли", "edgar": "Эдгар", "el_primo": "Эль Примо", "jacky": "Джеки", "bull": "Булл", "frank": "Фрэнк", "bea": "Беа", "gus": "Гас"}

presets = sorted(os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(ROOT, "presets", "*.json")))
choice = sys.argv[1] if len(sys.argv) > 1 else None
if choice is None:
    for i, p in enumerate(presets, 1):
        print(f"  {i}. {NAMES.get(p, p)}")
    a = input("Номер бойца: ").strip()
    choice = presets[int(a) - 1] if a.isdigit() and 0 < int(a) <= len(presets) else a
if choice not in presets:
    print(f"Нет пресета '{choice}'. Есть: {', '.join(presets)}")
    sys.exit(1)

cfg_path = os.path.join(ROOT, "config.json")
old = json.load(open(cfg_path, encoding="utf-8")) if os.path.exists(cfg_path) else {}
new = json.load(open(os.path.join(ROOT, "presets", choice + ".json"), encoding="utf-8"))
for k in KEEP:
    if k in old:
        new[k] = old[k]
tmp = cfg_path + ".tmp"
json.dump(new, open(tmp, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
os.replace(tmp, cfg_path)
print(f"Готово: бот играет за {NAMES.get(choice, choice)}.")
