"""Автоматика меню Brawl Stars: лобби -> ИГРАТЬ, экран итогов -> ИГРАТЬ СНОВА.

Смотрит через ADB (скриншот устройства 1920x1080), нажимает тоже через ADB (input tap),
поэтому мышь и фокус окна не нужны. Нажимает ТОЛЬКО известные безопасные кнопки:
  * лобби:          ИГРАТЬ
  * итоги матча:    ИГРАТЬ СНОВА
  * подбор игроков: ничего (ждём; красную «Выйти» не трогаем)
  * незнакомый экран дольше 12 с СРАЗУ ПОСЛЕ МАТЧА: кнопка «Назад» Android (закрывает окна/итоги),
    не больше 3 раз подряд. В лобби «Назад» не жмём - в команде это может выкинуть из неё.
  * команда с друзьями: на кнопке внизу справа «ГОТОВО» -> один раз жмём F (раскладка BlueStacks
    нажимает эту кнопку). Надпись после нажатия меняется, поэтому «готов» не снимается повторным нажатием;
    если через 4 с «ГОТОВО» всё ещё там (F не сработала) - нажимаем кнопку через ADB.
  * «ИГРАТЬ» в лобби - не чаще раза в 20 с: в команде лобби остаётся, пока лидер не запустит бой,
    а частые нажатия переключали «готов / не готов».
Нажатия сохраняются в debug/menus/ (только за последний матч), незнакомые экраны - в debug/unknown/
(хранятся последние 40 - по ним можно добавить новые кнопки).
"""
import json
import os
import re
import threading
import time

import cv2
import numpy as np

ROOT = os.environ.get("BS_ROOT") or os.path.dirname(os.path.abspath(__file__))
TPL_DIR = os.path.join(ROOT, "templates")
DBG_DIR = os.path.join(ROOT, "debug", "menus")
UNK_DIR = os.path.join(ROOT, "debug", "unknown")      # незнакомые экраны - не удаляются после матча
RESULT_SCREENS = ("play_again", "result_exit", "spectator_exit")
_CYR = str.maketrans("отвбгОТВБГ", "otb6rOTB6R")
READY_RE = re.compile(r"otob")                          # «ГОТОВО» (OCR читает как rOTOBO)
READY_BOX = (860, 760, 1920, 1080)                      # где искать кнопку (координаты 1920x1080)
LOBBY_RETAP = 20.0                                      # «ИГРАТЬ» в лобби - не чаще раза в столько секунд
RESULTS = os.path.join(ROOT, "results.jsonl")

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
        self.brawler_fn = lambda: None
        self.place_done = True       # место за этот матч уже записано (сбрасывается, когда идёт бой)
        self.ocr = None
        self.ocr_failed = False
        self.same = 0
        self.prev_tapped = None
        self.last_result_t = 0.0
        self.ready_fn = None         # нажать F (задаёт бот); вернёт True, если нажатие ушло в BlueStacks
        self.last_ready_check = 0.0
        self.ready_press_t = 0.0
        self.ready_tries = 0     # когда последний раз видели экран итогов (после него «Назад» можно)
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
        d = UNK_DIR if why == "unknown" else DBG_DIR
        os.makedirs(d, exist_ok=True)
        cv2.imwrite(os.path.join(d, time.strftime(f"%m%d_%H%M%S_{why}.jpg")), cv2.resize(img, (960, 540)))
        if d == UNK_DIR:                       # храним последние 40
            files = sorted(f for f in os.listdir(d) if f.endswith(".jpg"))
            for f in files[:-40]:
                try:
                    os.remove(os.path.join(d, f))
                except OSError:
                    pass

    def _ocr_engine(self):
        if self.ocr is None and not self.ocr_failed:
            try:
                from rapidocr_onnxruntime import RapidOCR
                self.ocr = RapidOCR()
            except Exception as e:
                self.ocr_failed = True
                self.log(f"OCR недоступен ({e})")
        return self.ocr

    def find_ready(self, img):
        """Кнопка «ГОТОВО» (лобби команды) -> её центр в координатах экрана устройства или None."""
        eng = self._ocr_engine()
        if eng is None:
            return None
        x1, y1, x2, y2 = READY_BOX
        crop = img[y1:min(y2, img.shape[0]), x1:min(x2, img.shape[1])]
        if crop.size == 0:
            return None
        try:
            res, _ = eng(crop)
        except Exception:
            return None
        for box, text, _ in (res or []):
            if READY_RE.search(text.translate(_CYR).lower().replace(" ", "")):
                xs, ys = [p[0] for p in box], [p[1] for p in box]
                return int(x1 + sum(xs) / 4), int(y1 + sum(ys) / 4)
        return None

    def handle_ready(self, img, now):
        """Командное лобби: «ГОТОВО» на экране -> F (один раз). True - экран обработан."""
        if now - self.last_ready_check < 2.5:
            return False
        self.last_ready_check = now
        pos = self.find_ready(img)
        if pos is None:
            self.ready_tries = 0
            return False
        if now - self.ready_press_t < 4.0:           # только что нажали - ждём, пока надпись сменится
            return True
        if self.ready_tries == 0 and self.ready_fn:
            sent = self.ready_fn()
            self.log("МЕНЮ: команда - на кнопке «ГОТОВО», нажал F" if sent else
                     "МЕНЮ: команда - «ГОТОВО», но BlueStacks не на переднем плане, жму кнопку через ADB")
            if not sent:
                self.tap(pos[0], pos[1], "ready", img)
        else:                                          # F не сработала - жмём саму кнопку
            self.tap(pos[0], pos[1], "ready", img)
        self.ready_tries += 1
        self.ready_press_t = now
        self.last_tap = now
        return True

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
        if not self.place_done and screen in (None, "play_again", "result_exit"):
            self.read_place(img)
        if screen in RESULT_SCREENS:
            self.last_result_t = now
        if screen in (None, "lobby") and not self.battle_fn() and self.handle_ready(img, now):
            if screen != self.last_screen or self.last_screen != "team_ready":
                self.last_screen = "team_ready"
            return "team_ready"
        if screen is None and not self.battle_fn() and now - self.last_unknown_save > 15:
            self.last_unknown_save = now          # незнакомые экраны вне боя - на проверку
            self.save(img, "unknown")
        if screen != self.last_screen:
            self.log(f"МЕНЮ: экран {screen or 'незнакомый'} (совпадение {score:.2f})")
            self.last_screen = screen
        if screen is None:
            self.unknown_since = self.unknown_since or now
            after_match = now - self.last_result_t < 90      # «Назад» - только чтобы закрыть окна после матча
            if (self.allow_back and after_match and not self.battle_fn() and now - self.unknown_since > 12
                    and self.backs < 3 and now - self.last_tap > 4):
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
        if screen == "lobby" and self.prev_tapped == "lobby":
            wait = LOBBY_RETAP                 # нажали «ИГРАТЬ», а лобби осталось - ждём команду, не дёргаем
        if pos and now - self.last_tap > wait:
            self.tap(pos[0], pos[1], screen, img)
            self.prev_tapped = screen
        return screen


    # ---------- место в матче (OCR заголовка «Место: N» на экране итогов) ----------
    def read_place(self, img):
        if self.ocr is None and not self.ocr_failed:
            try:
                from rapidocr_onnxruntime import RapidOCR
                self.ocr = RapidOCR()
            except Exception as e:
                self.ocr_failed = True
                self.log(f"OCR недоступен ({e}) - место в матче не записывается")
        if self.ocr is None:
            return
        head = cv2.resize(img[0:170, 0:760], None, fx=1.5, fy=1.5)
        try:
            res, _ = self.ocr(head)
        except Exception:
            return
        text = " ".join(r[1] for r in (res or []))
        mt = re.search(r"[TТ][OО0]\s*[:;.]?\s*(\d{1,2})", text)
        if not mt:
            return
        place = int(mt.group(1))
        if not 1 <= place <= 10:
            return
        self.place_done = True
        rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "place": place, "brawler": self.brawler_fn()}
        with open(RESULTS, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        allr = [json.loads(l) for l in open(RESULTS, encoding="utf-8") if l.strip()]
        top4 = sum(r["place"] <= 4 for r in allr) / len(allr)
        wins = sum(r["place"] == 1 for r in allr)
        self.log(f"МЕСТО: {place}  (всего {len(allr)} матчей: 1-х мест {wins}, топ-4 {top4:.0%})")

    # ---------- фоновый поток: ADB медленный, бой не должен его ждать ----------
    def run_forever(self, enabled_fn):
        def loop():
            while not self.stop:
                try:
                    if enabled_fn():
                        self.step()
                    else:
                        if self.battle_fn():
                            self.place_done = False  # идёт бой - после него снова прочитаем место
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
