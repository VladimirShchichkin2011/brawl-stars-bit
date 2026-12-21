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
import threading
import time

import cv2
import numpy as np

ROOT = os.environ.get("BS_ROOT") or os.path.dirname(os.path.abspath(__file__))  # общая папка бота (задаёт приложение)
TPL_DIR = os.path.join(ROOT, "templates")
DBG_DIR = os.path.join(ROOT, "debug", "menus")

# имя: (файл шаблона, область поиска x1,y1,x2,y2 в координатах 1920x1080, куда нажимать)
SCREENS = {
    "play_again": ("play_again.png", (1000, 880, 1560, 1080), (1290, 990)),
    "lobby": ("lobby_play.png", (1300, 840, 1920, 1080), (1654, 970)),
    "matchmaking": ("matchmaking_exit.png", (0, 880, 420, 1080), None),
    "result_exit": ("result_exit.png", (1400, 880, 1920, 1080), (1693, 995)),  # итоги без «ИГРАТЬ СНОВА»: «ВЫЙТИ» в лобби
    "spectator_exit": ("spectator_exit.png", (820, 920, 1100, 1060), (957, 995)),  # погиб, смотрим чужой бой: «Выйти»
}
MENU_SCREENS = set(SCREENS)
# если на экране видно несколько кнопок - какую считать главной
PRIORITY = ["play_again", "lobby", "spectator_exit", "matchmaking", "result_exit"]          # на любом из них клавиатуру трогать НЕЛЬЗЯ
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
        self.screen = None           # последний распознанный экран (None - незнакомый/бой)
        self.screen_t = 0.0
        self.battle_fn = lambda: False
        self.last_unknown_save = 0
        self.stop = False
        self.save_shots = True       # False - вообще не сохранять снимки на диск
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
        self.save(img, why)

    def save(self, img, why):
        if not self.save_shots:
            return
        os.makedirs(DBG_DIR, exist_ok=True)
        cv2.imwrite(os.path.join(DBG_DIR, time.strftime(f"%H%M%S_{why}.jpg")), cv2.resize(img, (960, 540)))

    # ---------- распознавание ----------
    def classify(self, img):
        scores = {}
        for name, (_, (x1, y1, x2, y2), _) in SCREENS.items():
            roi = img[y1:min(y2, img.shape[0]), x1:x2]
            t = self.tpl[name]
            if roi.shape[0] < t.shape[0] or roi.shape[1] < t.shape[1]:
                continue
            scores[name] = float(cv2.matchTemplate(roi, t, cv2.TM_CCOEFF_NORMED).max())
        for name in PRIORITY:
            if scores.get(name, 0) >= THRESH:
                return name, scores[name]
        return None, max(scores.values(), default=0.0)

    # ---------- один шаг (вызывать раз в 1-2 с, когда боя нет) ----------
    def step(self):
        img = self.screenshot()
        if img is None:
            return "no_adb"
        screen, score = self.classify(img)
        now = time.time()
        self.screen, self.screen_t = screen, now
        if screen is None and not self.battle_fn() and now - self.last_unknown_save > 15:
            self.last_unknown_save = now          # незнакомые экраны вне боя - на проверку
            if len(os.listdir(DBG_DIR)) < 200:
                self.save(img, "unknown")
        if screen != self.last_screen:
            self.log(f"МЕНЮ: экран {screen or 'незнакомый'} (совпадение {score:.2f})")
            self.last_screen = screen
        if screen is None:
            self.unknown_since = self.unknown_since or now
            if self.allow_back and not self.battle_fn() and now - self.unknown_since > 12 and self.backs < 3 and now - self.last_tap > 4:
                self.save(img, "unknown")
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


    # ---------- фоновый поток: ADB медленный, бой не должен его ждать ----------
    def run_forever(self, enabled_fn):
        def loop():
            while not self.stop:
                try:
                    if enabled_fn():
                        self.step()
                    else:
                        img = self.screenshot()      # всё равно следим за экраном - для блокировки клавиш
                        if img is not None:
                            self.screen, self.screen_t = self.classify(img)[0], time.time()
                except Exception as e:
                    self.log(f"МЕНЮ: ошибка {e}")
                    self.dev = None
                time.sleep(1.5)
        threading.Thread(target=loop, daemon=True).start()

    def menu_now(self, max_age=3.0):
        """Сейчас точно меню (лобби/итоги/подбор)? Тогда никаких клавиш."""
        return self.screen in MENU_SCREENS and time.time() - self.screen_t < max_age
