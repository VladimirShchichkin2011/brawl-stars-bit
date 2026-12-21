"""Сохраняет скриншот Brawl Stars каждые полсекунды, пока ты играешь.
Сам находит окно BlueStacks, где открыта игра. Остановить — Ctrl+C или закрыть окно."""
import hashlib, os, sys, time, adbutils

BS = "com.supercell.brawlstars"


def find_device():
    for d in adbutils.adb.device_list():
        try:
            if d.app_current().package == BS:
                return d
        except Exception:
            pass
    return None


d = find_device()
if d is None:
    print("Не нашёл BlueStacks с открытой Brawl Stars. Открой игру и запусти снова.")
    input("Enter — выход")
    sys.exit(1)
print(f"Пишу с устройства {d.serial}")
os.makedirs("frames", exist_ok=True)
i = len(os.listdir("frames"))
last, same = None, 0
print("Пишу кадры в папку frames. Играй! Ctrl+C — стоп")
try:
    while True:
        img = d.screenshot().convert("RGB")
        h = hashlib.md5(img.tobytes()).hexdigest()
        same = same + 1 if h == last else 0
        last = h
        if same == 20:
            print("  ВНИМАНИЕ: 20 одинаковых кадров подряд — картинка не меняется!")
        if same == 0:                      # одинаковые кадры не сохраняем
            img.save(f"frames/f{i:05d}.jpg", quality=90)
            i += 1
            if i % 20 == 0:
                print(f"  кадров: {i}")
        time.sleep(0.5)
except KeyboardInterrupt:
    print(f"Сохранено кадров: {i}")
