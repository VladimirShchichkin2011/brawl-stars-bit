"""Автоматика меню Brawl Stars: лобби -> ИГРАТЬ, экран итогов -> ИГРАТЬ СНОВА.

Смотрит через ADB (скриншот устройства 1920x1080), нажимает тоже через ADB (input tap),
поэтому мышь и фокус окна не нужны. Нажимает ТОЛЬКО известные безопасные кнопки:
  * лобби:          ИГРАТЬ
  * итоги матча:    ИГРАТЬ СНОВА
  * подбор игроков: ничего (ждём; красную «Выйти» не трогаем)
  * незнакомый экран дольше 12 с: кнопка «Назад» Android (закрывает окна/итоги), не больше 3 раз подряд.
Каждое нажатие и каждый незнакомый экран сохраняются в debug/menus/ для проверки.
"""
import os
import time

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
TPL_DIR = os.path.join(ROOT, "templates")
DBG_DIR = os.path.join(ROOT, "debug", "menus")

# имя: (файл шаблона, область поиска x1,y1,x2,y2 в координатах 1920x1080, куда нажимать)
SCREENS = {
    "play_again": ("play_again.png", (1000, 880, 1560, 1080), (1290, 990)),
    "lobby": ("lobby_play.png", (1300, 840, 1920, 1080), (1654, 970)),
    "matchmaking": ("matchmaking_exit.png", (0, 880, 420, 1080), None),
}
THRESH = 0.72


class MenuNavigator:
    def __init__(self, log, serial=None):
        self.log = log
        self.dev = None
        self.serial = serial
        self.tpl = {k: cv2.imread(os.path.join(TPL_DIR, f)) for k, (f, _, _) in SCREENS.items()}
        self.unknown_since = None
        self.backs = 0
        self.last_tap = 0
        self.last_screen = None
        self.taps = 0
        self.allow_back = True
        self.same = 0
        self.prev_tapped = None
        os.makedirs(DBG_DIR, exist_ok=True)

    # ---------- ADB ----------
    def _device(self):
        if self.dev is not None:
            return self.dev
        import adbutils
        try:
            adbutils.adb.connect("127.0.0.1:5556", timeout=3)
        except Exception:
            pass
        for d in adbutils.adb.device_list():
            try:
                if self.serial and d.serial != self.serial:
                    continue
                if d.app_current().package == "com.supercell.brawlstars":
                    self.dev = d
                    self.log(f"ADB: игра найдена на {d.serial}")
                    return d
            except Exception:
                continue
        return None

    def screenshot(self):
        d = self._device()
        if d is None:
            return None
        try:
            img = np.array(d.screenshot().convert("RGB"))[:, :, ::-1]
        except Exception as e:
            self.log(f"ADB скриншот не удался: {e}")
            self.dev = None
            return None
        if img.shape[1] != 1920:
            img = cv2.resize(img, (1920, int(img.shape[0] * 1920 / img.shape[1])))
        return np.ascontiguousarray(img)

    def tap(self, x, y, why, img):
        self.dev.click(int(x), int(y))
        self.taps += 1
        self.last_tap = time.time()
        self.log(f"МЕНЮ: нажал «{why}» ({x}, {y})")
        cv2.imwrite(os.path.join(DBG_DIR, time.strftime(f"%H%M%S_{why}.jpg")), cv2.resize(img, (960, 540)))

    # ---------- распознавание ----------
    def classify(self, img):
        best, best_s = None, 0.0
        for name, (_, (x1, y1, x2, y2), _) in SCREENS.items():
            roi = img[y1:min(y2, img.shape[0]), x1:x2]
            t = self.tpl[name]
            if roi.shape[0] < t.shape[0] or roi.shape[1] < t.shape[1]:
                continue
            s = float(cv2.matchTemplate(roi, t, cv2.TM_CCOEFF_NORMED).max())
            if s > best_s:
                best, best_s = name, s
        return (best, best_s) if best_s >= THRESH else (None, best_s)

    # ---------- один шаг (вызывать раз в 1-2 с, когда боя нет) ----------
    def step(self):
        img = self.screenshot()
        if img is None:
            return "no_adb"
        screen, score = self.classify(img)
        now = time.time()
        if screen != self.last_screen:
            self.log(f"МЕНЮ: экран {screen or 'незнакомый'} (совпадение {score:.2f})")
            self.last_screen = screen
        if screen is None:
            self.unknown_since = self.unknown_since or now
            if self.allow_back and now - self.unknown_since > 12 and self.backs < 3 and now - self.last_tap > 4:
                cv2.imwrite(os.path.join(DBG_DIR, time.strftime("%H%M%S_unknown.jpg")), cv2.resize(img, (960, 540)))
                self.dev.keyevent(4)            # «Назад»
                self.backs += 1
                self.last_tap = now
                self.log("МЕНЮ: незнакомый экран 12 с - нажал «Назад»")
            return "unknown"
        self.unknown_since = None
        self.backs = 0
        pos = SCREENS[screen][2]
        # одну и ту же кнопку жмём не чаще раза в 3 с, а если экран не меняется после 3 нажатий - раз в 15 с
        self.same = self.same + 1 if screen == self.prev_tapped else 0
        wait = 3 if self.same < 3 else 15
        if pos and now - self.last_tap > wait:
            self.tap(pos[0], pos[1], screen, img)
            self.prev_tapped = screen
        return screen
