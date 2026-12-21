"""Показывает все эмуляторы, которые видит ADB, и что на каждом открыто."""
import adbutils

BS = "com.supercell.brawlstars"
devices = adbutils.adb.device_list()
print(f"ADB видит устройств: {len(devices)}")
for d in devices:
    try:
        app = d.app_current().package
    except Exception as e:
        app = f"не удалось узнать ({e})"
    name = d.serial.replace(":", "_").replace(".", "-")
    try:
        d.screenshot().convert("RGB").save(f"check_{name}.jpg", quality=80)
        shot = f"check_{name}.jpg"
    except Exception as e:
        shot = f"скриншот не получился ({e})"
    mark = "  <-- ТУТ BRAWL STARS" if app == BS else ""
    print(f"- {d.serial}: открыто {app}; кадр: {shot}{mark}")
if not any(d.app_current().package == BS for d in devices):
    print("\nBrawl Stars не найден ни на одном устройстве ADB.")
    print("Скорее всего, игра запущена в другом окне BlueStacks, где ADB выключен.")
