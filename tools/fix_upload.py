"""Чистит папку roboflow_upload:
1) уносит папку preview наружу (её нельзя загружать в Roboflow — там рамки нарисованы прямо на картинках);
2) из кадров без единой рамки (меню, лобби, загрузка) оставляет только каждый 4-й как «пустые примеры»."""
import os, shutil

up = "roboflow_upload"
if os.path.isdir(os.path.join(up, "preview")):
    if os.path.exists("preview"):
        shutil.rmtree("preview")
    shutil.move(os.path.join(up, "preview"), "preview")
    print("preview перенесена из roboflow_upload в bs-bot\\preview")

img_dir, lb_dir = os.path.join(up, "train", "images"), os.path.join(up, "train", "labels")
old = os.path.join("_old", "empty_frames")
os.makedirs(old, exist_ok=True)
empty = [f for f in sorted(os.listdir(lb_dir))
         if f.endswith(".txt") and os.path.getsize(os.path.join(lb_dir, f)) == 0]
moved = 0
for k, f in enumerate(empty):
    if k % 4 == 0:
        continue
    for src in (os.path.join(lb_dir, f), os.path.join(img_dir, f[:-4] + ".jpg")):
        if os.path.exists(src):
            shutil.move(src, os.path.join(old, os.path.basename(src)))
    moved += 1
left = len(os.listdir(img_dir))
print(f"Пустых кадров было {len(empty)}, убрано {moved} в _old\\empty_frames.")
print(f"В roboflow_upload осталось кадров: {left}")
