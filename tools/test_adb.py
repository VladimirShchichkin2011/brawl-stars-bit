import adbutils

d = adbutils.adb.device("127.0.0.1:5556")
img = d.screenshot()
img.save("shot.png")
print("Скриншот сохранён:", img.size)
