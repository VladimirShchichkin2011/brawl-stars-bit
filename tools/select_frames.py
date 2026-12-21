"""Отбирает кадры для разметки: берёт каждый N-й кадр из frames в папку to_label."""
import os, shutil, sys

N = int(sys.argv[1]) if len(sys.argv) > 1 else 3
os.makedirs("to_label", exist_ok=True)
frames = sorted(f for f in os.listdir("frames") if f.endswith(".jpg"))
picked = frames[::N]
for f in picked:
    shutil.copy(os.path.join("frames", f), os.path.join("to_label", f))
print(f"Всего кадров: {len(frames)}, отобрано в to_label: {len(picked)}")
