"""Автоматика меню Brawl Stars: лобби -> ИГРАТЬ, экран итогов -> ИГРАТЬ СНОВА.

Смотрит через ADB (скриншот устройства 1920x1080), нажимает тоже через ADB (input tap),
поэтому мышь и фокус окна не нужны. Нажимает ТОЛЬКО известные безопасные кнопки:
  * лобби:          ИГРАТЬ
  * итоги матча:    ИГРАТЬ СНОВА; нет её или не срабатывает (3 нажатия, 12 с) - синяя кнопка справа внизу
                    («ДАЛЕЕ», потом «ВЫЙТИ»), и из лобби - снова ИГРАТЬ
    В паре/команде: жёлтая кнопка (напарник поднял руку, идёт отсчёт «6с.») - жмём сразу, пока время не вышло;
    серая (напарник отказался) - «ДАЛЕЕ», «ВЫЙТИ», ИГРАТЬ
  * подарок «ПОБЕДЫ ДНЯ», звёздный приз: нажимаем в середину, пока не откроется и не закроется
  * окна сразу после матча (награды, новости): «ПРОДОЛЖИТЬ», «ЗАБРАТЬ», «ПОНЯТНО», «ЗАКРЫТЬ»... Покупки,
    цены и магазин не нажимаются никогда (проверка hands.check_tap)
  * подбор игроков: ничего (ждём; красную «Выйти» не трогаем)
  * незнакомый экран дольше 12 с СРАЗУ ПОСЛЕ МАТЧА: кнопка «Назад» Android (закрывает окна/итоги),
    не больше 3 раз подряд. В лобби «Назад» не жмём - в команде это может выкинуть из неё.
  * команда с друзьями: на кнопке внизу справа «ГОТОВО» -> один раз жмём F (раскладка BlueStacks
    нажимает эту кнопку). Надпись после нажатия меняется, поэтому «готов» не снимается повторным нажатием;
    если через 4 с «ГОТОВО» всё ещё там (F не сработала) - нажимаем кнопку через ADB.
  * «ИГРАТЬ» в лобби - не чаще раза в 20 с: в команде лобби остаётся, пока лидер не запустит бой,
    а частые нажатия переключали «готов / не готов».
  * окно «Отключение из-за неактивности»: жмём «ПЕРЕЗАГРУЗИТЬ». Если за полчаса выкинуло 3 раза -
    в новые бои не заходим (значит, бот не может играть, и нечего портить бои другим и терять кубки).
Итоги матча: место, кубки бойца и всего на аккаунте -> results.jsonl. Если боец не погиб, а место не
прочиталось, это 1 место ("guess": true), снимок таких итогов остаётся в debug/places/.
* цель командира (goals.py): набрали нужные кубки или попросили остановиться - новый бой не начинаем.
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

import goals

ROOT = os.environ.get("BS_ROOT") or os.path.dirname(os.path.abspath(__file__))
TPL_DIR = os.path.join(ROOT, "templates")
DBG_DIR = os.path.join(ROOT, "debug", "menus")
PLACE_DIR = os.path.join(ROOT, "debug", "places")     # итоги, где место не прочиталось
UNK_DIR = os.path.join(ROOT, "debug", "unknown")      # незнакомые экраны - не удаляются после матча
RESULT_SCREENS = ("play_again", "result_exit", "result_next", "spectator_exit")
_CYR = str.maketrans("отвбгОТВБГ", "otb6rOTB6R")
READY_RE = re.compile(r"otob")                          # «ГОТОВО» (OCR читает как rOTOBO)
READY_BOX = (860, 760, 1920, 1080)                      # где искать кнопку (координаты 1920x1080)
LOBBY_RETAP = 20.0                                      # «ИГРАТЬ» в лобби - не чаще раза в столько секунд
RESULTS = os.path.join(ROOT, "results.jsonl")
# OCR путает кириллицу с латиницей: приводим похожие буквы к одному виду
_LOOK = str.maketrans("оаеёрсхукмтнвпгзиОАЕЁРСХУКМТНВПГЗИбБдДчЧ", "oaeepcxykmthbnr3uoaeepcxykmthbnr3u66dd44")
# победа: «Победа», «Твоя команда лучше всех!», «Ты лучше всех!» (OCR: TBon KOMaHAa Jyywe Bcex!)
WIN_RE = re.compile(r"n[o0][6b]e|d[sb6]ea[a4]|y[y4]?[wuш]e?.{0,2}bce[xk]|k[o0]mah?.{1,5}y[y4]?[wuш]")
_DIGIT = {"g": 6, "b": 6, "6": 6, "s": 5, "z": 2, "q": 9, "i": 1, "l": 1, "|": 1, "!": 1}     # цифра, которую OCR принял за букву
RELOAD_RE = re.compile(r"epe3a.{0,3}[pr]?y3")           # «ПЕРЕЗАГРУЗИТЬ»
RELOGIN_RE = re.compile(r"[on]bt.?[op]phb|phb.{1,5}bxo")     # «ПОВТОРНЫЙ ВХОД» (подключение прервано)
KICK_LIMIT, KICK_WINDOW = 3, 1800.0


def look(t):
    return t.translate(_LOOK).lower().replace(" ", "")


def make_ocr():
    """OCR в один поток. По умолчанию он занимает все ядра почти на секунду, и бот с эмулятором тормозят."""
    try:
        import onnxruntime as ort
        if not getattr(ort, "_bs_one_thread", False):
            base = ort.SessionOptions

            def options():
                o = base()
                o.intra_op_num_threads = 1
                o.inter_op_num_threads = 1
                return o
            ort.SessionOptions = options
            ort._bs_one_thread = True
    except Exception:
        pass
    from rapidocr_onnxruntime import RapidOCR
    eng = RapidOCR()
    # распознаватель умеет переворачивать строки и иногда переворачивает нормальные: «931/1000» -> «000L/LE6».
    # В игре перевёрнутых надписей нет - выключаем
    for a in ("use_cls", "use_angle_cls"):
        if hasattr(eng, a):
            setattr(eng, a, False)
    return eng


def parse_place(text):
    """Место из заголовка итогов («Место: 7») или 1 для «Победа»; None - не прочиталось."""
    t = "#".join(look(x) for x in ([text] if isinstance(text, str) else text))
    m = re.search(r"t[o0][:;.,]*#?(10|[1-9])(?!\d)", t)        # # - «Место:» и число прочитались отдельно
    if m:
        return int(m.group(1))
    if WIN_RE.search(t):
        return 1
    m = re.search(r"mect[o0][:;.,]?([a-z|!])(?![a-z0-9])", t)
    return _DIGIT.get(m.group(1)) if m else None


def parse_trophies(text):
    """«805/1000» -> 805"""
    m = re.search(r"(\d{1,6})\s*/\s*(\d{2,6})", text.replace("O", "0").replace("o", "0"))
    if not m or int(m.group(1)) > int(m.group(2)):
        return None
    return int(m.group(1))


def lobby_cups(nav, img):
    """Кубки выбранного бойца в лобби (число над ним) или None. Оставляем только белый цвет: иначе OCR
    принимает значок кубка за цифру («408» -> «2408»). Цифры считаем и по картинке: OCR иногда теряет последнюю
    («930» -> «93»), такое чтение не берём. Правее числа стоит уровень силы - это другая группа цифр."""
    c = cv2.resize(img[140:225, 700:1300], None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    h = cv2.cvtColor(c, cv2.COLOR_BGR2HSV)
    m = ((h[:, :, 1] < 70) & (h[:, :, 2] > 170)).astype(np.uint8)
    eng = nav._ocr_engine()
    rec = getattr(eng, "text_recognizer", None) or getattr(eng, "text_rec", None)
    if rec is None:
        return None
    n, _, st, _ = cv2.connectedComponentsWithStats(m)
    dig = sorted((int(x), int(y), int(w), int(hh)) for x, y, w, hh, ar in st[1:n] if 36 <= hh <= 72 and 8 <= w <= 50 and ar > 0.25 * w * hh)
    groups = []                                    # цифры одного числа стоят вплотную и на одной высоте
    for d in dig:
        if groups and d[0] - (groups[-1][-1][0] + groups[-1][-1][2]) < 24 and abs(d[1] - groups[-1][-1][1]) < 10 and abs(d[3] - groups[-1][-1][3]) < 10:
            groups[-1].append(d)
        else:
            groups.append([d])
    for g in groups:
        if len(g) > 4:
            continue
        x1, y1 = max(0, g[0][0] - 24), max(0, min(d[1] for d in g) - 24)
        x2, y2 = g[-1][0] + g[-1][2] + 24, max(d[1] + d[3] for d in g) + 24
        part = np.zeros_like(m)
        for d in g:
            part[d[1]:d[1] + d[3], d[0]:d[0] + d[2]] = m[d[1]:d[1] + d[3], d[0]:d[0] + d[2]]
        part = cv2.copyMakeBorder(cv2.cvtColor(255 - part[y1:y2, x1:x2] * 255, cv2.COLOR_GRAY2BGR), 0, 0, 10, 10, cv2.BORDER_CONSTANT, value=(255, 255, 255))
        votes = {}
        thin = cv2.dilate(part, np.ones((3, 3), np.uint8))      # буквы чёрные: расширяем белое - цифры тоньше, просветы шире
        for pic, k in ((part, 1.0), (part, 0.7), (part, 1.5), (thin, 1.0), (thin, 0.7), (part, 0.5)):
            if votes and max(votes.values()) >= 2:
                break
            pic = cv2.resize(pic, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
            try:                                    # место числа уже знаем: читаем вырезку целиком, без поиска текста
                res = rec([pic])[0]
                t = str(res[0][0]).strip() if res else ""
            except Exception:
                return None
            t = t.replace("O", "0").replace("o", "0").replace("О", "0")
            if re.fullmatch(r"\d{1,4}", t) and len(t) == len(g):
                votes[int(t)] = votes.get(int(t), 0) + 1
        if votes:
            v = max(votes, key=votes.get)
            # первое же число слева - кубки; одинокое маленькое может быть уровнем силы (1-11)
            return v if len(groups) > 1 or v > 11 else None
        return None                                # первое число не разобрали; следующее - уже уровень силы, его не выдаём за кубки
    return None


BADGE_LOBBY = (720, 130, 830, 215)                      # значок ранга бойца: в лобби и на экране бойца
BADGE_CARD = (35, 385, 145, 510)


def has_prime(img, box=BADGE_LOBBY):
    """Прайм уже взят: значок ранга фиолетовый (до прайма - от коричневого до золотого), а кубки идут заново от нуля."""
    x1, y1, x2, y2 = box
    h = cv2.cvtColor(img[y1:y2, x1:x2], cv2.COLOR_BGR2HSV).reshape(-1, 3)
    c = h[(h[:, 1] > 110) & (h[:, 2] > 60)]
    if len(c) < 200:
        return False
    return bool(((c[:, 0] > 118) & (c[:, 0] < 142)).mean() > 1.5 * ((c[:, 0] < 25) | (c[:, 0] > 172)).mean())


# имя: (файл шаблона, область поиска x1,y1,x2,y2 в координатах 1920x1080, куда нажимать)
SCREENS = {
    "play_again": ("play_again.png", (1000, 880, 1560, 1080), (1290, 990)),
    "lobby": ("lobby_play.png", (1300, 840, 1920, 1080), (1654, 970)),
    "matchmaking": ("matchmaking_exit.png", (0, 880, 420, 1080), None),
    "result_exit": ("result_exit.png", (1400, 880, 1920, 1080), (1693, 995)),  # итоги без «ИГРАТЬ СНОВА»: «ВЫЙТИ» в лобби
    "spectator_exit": ("spectator_exit.png", (820, 920, 1100, 1060), (957, 995)),  # погиб, смотрим чужой бой: «Выйти»
}
NEXT_POS = (1693, 995)                                  # синяя кнопка справа внизу на итогах: «ДАЛЕЕ» / «ВЫЙТИ»
MENU_SCREENS = set(SCREENS) | {"result_next"}
AFTER_MATCH = 180.0                                     # столько секунд после боя ищем кнопки итогов и окон
# что можно нажать в окне после матча (сравниваем с допуском на ошибки OCR, вся надпись целиком)
POPUP_WORDS = ["продолжить", "далее", "забрать", "получить", "пропустить", "понятно", "закрыть", "позже", "хорошо", "принять", "вперёд", "bepea"]      # bepea - так OCR читает «ВПЕРЁД»
# заголовок экрана с подарком: его открывают нажатиями в середину
GIFT_RE = re.compile(r"[o0][s56b][e3][adl4]?b?[i1l|]?[ad4][h]")          # «ПОБЕДЫ ДНЯ» (OCR: NOSEAbI AHA, O6EAbIAHA)
GIFT_WORDS = ["звёздный приз", "звёздный дроп"]
GIFT_POS = ((960, 600), (960, 330), (520, 600), (1400, 520))              # куда нажимать: первое место, где нет цифр и кнопок
GIFT_TIME = 14.0                                        # столько секунд после последнего узнанного подарка ещё нажимаем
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
        self.place = None            # прочитанное место, ещё не записанное (ждём экран с кубками)
        self.place_tries = 0         # сколько раз не смогли прочитать место на экране итогов
        self.died = False            # в этом матче видели «Выйти» после гибели -> это точно не 1 место
        self.kind_fn = lambda: None  # что было написано в бою: "solo" | "duo" | "timer"
        self.trophies = None         # (время, кубков на аккаунте) после прошлого матча
        self.battle_slow_fn = lambda: False   # True - бой уверенно подтверждён, экран можно проверять реже
        self.battle_since = None     # с какого момента идёт бой
        self.kicks = []              # когда выкидывало за неактивность
        self.kick_logged = False
        self.last_reload = 0.0
        self.ocr = None
        self.ocr_failed = False
        self.same = 0
        self.prev_tapped = None
        self.last_result_t = 0.0
        self.ready_fn = None         # нажать F (задаёт бот); вернёт True, если нажатие ушло в BlueStacks
        self.last_ready_check = 0.0
        self.ready_press_t = 0.0
        self.mem = None              # проверенные нажатия, которым научил командир (hands.Memory)
        self.mem_try = None          # (запись, снимок, когда нажали) - ждём, помогло ли
        self.mem_used = 0
        self.last_battle_t = 0.0     # когда последний раз шёл бой
        self.again_taps, self.again_t = 0, 0.0      # сколько раз и с какого времени жмём «ИГРАТЬ СНОВА» на этом экране
        self.popups, self.last_popup_look = 0, 0.0
        self.asked = 0.0             # когда последний раз звали командира
        self.gift_t = 0.0            # когда последний раз видели экран с подарком
        self.gift_taps, self.gift_look = 0, 0.0
        self.cups_t, self.hold_t = 0.0, 0.0      # кубки в лобби и остановка на цели (goals.py)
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
                self.ocr = make_ocr()
            except Exception as e:
                self.ocr_failed = True
                self.log(f"OCR недоступен ({e})")
        return self.ocr

    def read(self, img, box, k, soft=False):
        """Текст в области (координаты 1920x1080) -> [(текст, x, y центра)]"""
        eng = self._ocr_engine()
        if eng is None:
            return []
        x1, y1, x2, y2 = box
        part = img[y1:y2, x1:x2]
        if soft:                                  # чуть размытую картинку OCR иногда читает лучше, чем чёткую
            part = cv2.resize(cv2.resize(part, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA), (x2 - x1, y2 - y1))
        try:
            res, _ = eng(cv2.resize(part, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC))
        except Exception:
            return []
        return [(t, x1 + sum(p[0] for p in b) / 4 / k, y1 + sum(p[1] for p in b) / 4 / k) for b, t, _ in (res or [])]

    # ---------- выкинуло за неактивность ----------
    @staticmethod
    def dialog_open(img):
        """Серое системное окно по центру (быстрая проверка по цвету, без OCR)."""
        c = img[440:645:4, 570:1350:4].astype(np.int16)
        if c.size == 0:
            return False
        return float(((np.abs(c - 66) < 9).all(axis=2)).mean()) > 0.6

    def handle_reload(self, img, now):
        if not self.dialog_open(img) or now - self.last_reload < 20:
            return False
        for t, x, y in self.read(img, (540, 410, 1390, 670), 1.0):
            if RELOGIN_RE.search(look(t)):                        # пропал интернет или сервер: бот не виноват, выкидыванием не считаем
                self.last_reload = now
                self.log("МЕНЮ: подключение прервано - нажимаю «Повторный вход»")
                self.place, self.place_done = None, True
                self.tap(x, y, "relogin", img)
                return True
            if RELOAD_RE.search(look(t)):
                self.last_reload = now
                self.kicks = [k for k in self.kicks if now - k < KICK_WINDOW] + [now]
                self.log(f"МЕНЮ: выкинуло за неактивность ({len(self.kicks)}-й раз за полчаса) - перезагружаю игру")
                self.place, self.place_done = None, True          # итогов этого матча не будет
                self.tap(x, y, "reload", img)
                return True
        return False

    def too_many_kicks(self, now):
        self.kicks = [k for k in self.kicks if now - k < KICK_WINDOW]
        if len(self.kicks) < KICK_LIMIT:
            self.kick_logged = False
            return False
        if not self.kick_logged:
            self.kick_logged = True
            self.log(f"СТОП: за полчаса {KICK_LIMIT} раза выкинуло за неактивность. В новые бои не захожу - проверь бота")
        return True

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

    # ---------- итоги без «ИГРАТЬ СНОВА» и окна после матча ----------
    def after_match(self, now):
        return now - max(self.last_result_t, self.last_battle_t) < AFTER_MATCH

    @staticmethod
    def again_color(img):
        """Цвет кнопки «ИГРАТЬ СНОВА»: "yellow" - можно нажать, "gray" - напарник отказался, None - её тут нет.
        Шаблон в паре не совпадает: на кнопке появляется отсчёт «6с.», а надпись сдвигается вверх."""
        c = cv2.cvtColor(img[950:1035:2, 1070:1480:2], cv2.COLOR_BGR2HSV).reshape(-1, 3)
        if not len(c):
            return None
        if ((c[:, 0] > 15) & (c[:, 0] < 32) & (c[:, 1] > 150) & (c[:, 2] > 180)).mean() > 0.35:
            return "yellow"
        return "gray" if ((c[:, 1] < 25) & (c[:, 2] > 140) & (c[:, 2] < 235)).mean() > 0.35 else None

    def next_button(self, img):
        """Синяя кнопка справа внизу («ДАЛЕЕ», «ВЫЙТИ», «ПРОДОЛЖИТЬ»): ровный синий цвет и белая надпись на нём."""
        c = cv2.cvtColor(img[950:1040:3, 1560:1830:3], cv2.COLOR_BGR2HSV).reshape(-1, 3)
        if not len(c):
            return False
        blue = float(((c[:, 0] > 100) & (c[:, 0] < 113) & (c[:, 1] > 150) & (c[:, 2] > 170)).mean())
        if not 0.5 < blue < 0.93:                          # 1.0 - это просто синий фон без кнопки
            return False
        import hands
        texts = [t for t, _, _ in self.read(img, (1430, 930, 1920, 1070), 1.0)]
        return any(sum(ch.isalpha() for ch in t) >= 3 for t in texts) and not any(hands.is_forbidden(t) for t in texts)

    def handle_gift(self, img, now):
        """«ПОБЕДЫ ДНЯ» и другие подарки: коробку и звезду открывают нажатиями в середину. True - занялись этим."""
        import hands
        if self._ocr_engine() is None:
            return False
        if now - self.gift_t > GIFT_TIME:
            self.gift_taps = 0
        if now - self.gift_look > 1.0:
            self.gift_look = now
            for t, _, _ in self.read(img, (0, 0, 1500, 260), 1.0):
                sk = hands.skel(t)
                if GIFT_RE.search(look(t)) or any(abs(len(sk) - len(hands.skel(g))) <= 3 and hands._dist(hands.skel(g), sk) <= 0.28 for g in GIFT_WORDS):
                    self.gift_t = now
                    break
        if now - self.gift_t > GIFT_TIME or self.gift_taps >= 30:
            return False
        if now - self.last_tap < 1.0:
            return True
        eyes = hands.Eyes()
        eyes.engine = self._ocr_engine()
        texts = eyes.texts(img)
        pos = next((p for p in GIFT_POS if hands.check_tap(texts, *p) is None), None)
        if pos is None:
            self.gift_t = 0.0                  # цена или магазин - это уже не подарок
            return False
        if now != self.gift_t and self.handle_popup(img, now):
            return True                        # подарок открылся, на экране кнопка «ЗАБРАТЬ» / «ПРОДОЛЖИТЬ»
        self.gift_taps += 1
        self.tap(*pos, "gift", img)
        return True

    @staticmethod
    def dimmed(img):
        """Окно поверх потемневшего экрана: по краям почти чёрно, а в середине светло."""
        v = img.max(axis=2)
        edge = max(float(np.percentile(e, 97)) for e in (v[:, :60], v[:, -60:], v[:40], v[-40:]))
        return edge < 16 and float(np.percentile(v[300:800:3, 500:1400:3], 90)) > 90

    def tap_outside(self, img, now):
        """Праздничное окно «Назад» не слушается, закрывается нажатием мимо него."""
        if not self.dimmed(img):
            return False
        self.last_tap = now
        self.log("МЕНЮ: окно поверх меню - нажал мимо него, чтобы закрыть")
        self.dev.click(1816, 557)
        return True

    def handle_popup(self, img, now):
        """Окно сразу после матча: нажимаем «ПРОДОЛЖИТЬ», «ЗАБРАТЬ», «ПОНЯТНО»... True - нажали."""
        import hands
        if self.popups >= 8 or now - self.last_popup_look < 3 or now - self.last_tap < 2.5 or self._ocr_engine() is None:
            return False
        self.last_popup_look = now
        eyes = hands.Eyes()
        eyes.engine = self._ocr_engine()
        texts = eyes.texts(img)
        for t in texts:
            sk = hands.skel(t["text"])
            for word in POPUP_WORDS:
                ws = hands.skel(word)
                if abs(len(sk) - len(ws)) <= 1 and hands._dist(ws, sk) <= 0.26 and hands.check_tap(texts, t["x"], t["y"]) is None:
                    self.popups += 1
                    self.tap(t["x"], t["y"], "popup", img)
                    self.log(f"МЕНЮ: окно после матча - нажал «{t['text']}»")
                    return True
        return False

    # ---------- незнакомый экран: вспомнить, чему научили, или позвать командира ----------
    def commander_alive(self):
        try:
            return time.time() - os.path.getmtime(os.path.join(ROOT, "commander_alive.json")) < 20
        except OSError:
            return False

    def handle_unknown(self, img, now):
        """True - занялись экраном сами (или им занят командир)."""
        import hands
        if self.mem is None:
            self.mem = hands.Memory()
            self.eyes = hands.Eyes()
            self.eyes.engine = self._ocr_engine()
        waited = now - self.unknown_since
        if waited > 3 and now - self.last_tap > 4 and self.mem_used < 6:
            it = self.mem.find(img)
            if it is not None:
                if it["act"] == "tap":
                    bad = hands.check_tap(self.eyes.texts(img), it["x"], it["y"]) if self.eyes.engine else None
                    if bad:
                        return False
                    self.dev.click(it["x"], it["y"])
                else:
                    self.dev.keyevent(4)
                self.mem_try, self.mem_used, self.last_tap = (it, img, now), self.mem_used + 1, now
                self.log(f"МЕНЮ: помню этот экран - нажал «{it['text']}» (научил командир)")
                return True
        if waited > 15 and self.commander_alive():
            if now - self.asked > 60:
                self.asked = now
                hands.jsave(hands.REQ_PATH, {"t": now, "why": "unknown"})
                self.log("МЕНЮ: не знаю этот экран - зову командира")
            return True
        return False

    def memory_feedback(self, screen, now):
        """Помогло ли запомненное нажатие? Нет - в следующий раз верим ему меньше."""
        if self.mem_try is None:
            return
        it, img, t = self.mem_try
        if screen is not None or now - t > 12:
            self.mem.learn(img, it["act"], it["x"], it["y"], it["text"], ok=screen is not None)
            self.mem_try = None

    @staticmethod
    def _locked():
        import hands
        return hands.locked()

    def goal_hold(self, now, margin=0):
        """Цель достигнута или попросили остановиться: в новый бой не идём, дальше действует foreman.py."""
        why = goals.hold(margin)
        if why and now - self.hold_t > 60:
            self.hold_t = now
            self.log(f"ЦЕЛЬ: {why} - новый бой не начинаю")
        return why

    def note_lobby(self, img, now):
        """Один раз за заход в лобби записать кубки бойца ."""
        if now - self.cups_t < 30:
            return
        c = lobby_cups(self, img)
        if c is not None:                      # ошибку чтения отсеет goals.estimate: число должно сходиться со счётом
            self.cups_t = now
            goals.jsave(goals.LOBBY, {"t": now, "cups": c, "brawler": self.brawler_fn()})

    # ---------- один шаг (вызывать раз в 1-2 с, когда боя нет) ----------
    def step(self):
        img = self.screenshot()
        if img is None:
            return "no_adb"
        screen, score = self.classify(img)
        now = time.time()
        color = None
        if screen in (None, "play_again", "result_exit") and not self.battle_fn() and self.after_match(now) and self.next_button(img):
            color = self.again_color(img)
            if color == "yellow":
                screen, score = "play_again", 1.0
            elif color == "gray" or screen is None:
                screen, score = "result_next", 1.0
        if color == "yellow" and self.again_taps == 0 and now - self.last_tap > 2 and not self.goal_hold(now, 12) and not self.too_many_kicks(now) and not self._locked():
            # напарник ждёт, а отсчёт идёт: сначала нажимаем, итоги читаем с этого же снимка
            self.again_taps, self.again_t = 1, now
            self.tap(*SCREENS["play_again"][2], "play_again", img)
            self.prev_tapped = "play_again"
        self.screen, self.screen_t = screen, now
        if screen == "spectator_exit":
            self.died = True
        if screen is None and self.handle_reload(img, now):
            return "reload"
        if not self.place_done and not self.results_ready(img, screen):
            return "reading"                  # место ещё не прочитали - кнопку пока не жмём (не дольше 3 попыток)
        if screen in RESULT_SCREENS:
            self.last_result_t = now
        self.memory_feedback(screen, now)
        import hands
        if hands.locked():                    # командир сейчас нажимает сам - не мешаем
            self.unknown_since = None
            return "commander"
        if screen == "lobby" and not self.battle_fn():
            self.note_lobby(img, now)
        if screen in (None, "lobby") and not self.battle_fn() and self.goal_hold(now):
            return "goal"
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
            if not self.battle_fn() and self.handle_gift(img, now):
                self.unknown_since = now
                return "gift"
            if (not self.battle_fn() and self.after_match(now) and now - self.unknown_since > 2
                    and self.handle_popup(img, now)):
                return "popup"
            if not self.battle_fn() and self.handle_unknown(img, now):
                return "unknown"
            if not self.battle_fn() and self.backs and now - self.last_tap > 4 and self.tap_outside(img, now):
                return "popup"
            # «Назад» - только чтобы закрыть окна после матча: итоги уже видели или боя нет давно (а не мигнула надпись)
            after_match = self.after_match(now) and (self.last_result_t > self.last_battle_t or now - self.last_battle_t > 25)
            if (self.allow_back and after_match and not self.battle_fn() and now - self.unknown_since > 12
                    and self.backs < 3 and now - self.last_tap > 4):
                self.dev.keyevent(4)            # «Назад»
                self.backs += 1
                self.last_tap = now
                self.log("МЕНЮ: незнакомый экран 12 с - нажал «Назад»")
            return "unknown"
        self.unknown_since = None
        if screen == "lobby":
            self.last_result_t = now if self.after_match(now) else self.last_result_t      # из лобби вышло окно - закроем и его
        self.backs = self.mem_used = self.popups = 0
        if screen != "play_again" and color != "gray":
            self.again_taps = 0
        if color == "gray" and self.again_taps and now - self.again_t < 6:
            return screen                      # только что подняли руку - дадим напарнику ответить
        pos = NEXT_POS if screen == "result_next" else SCREENS[screen][2]
        # одну и ту же кнопку жмём не чаще раза в 3 с, а если экран не меняется после 3 нажатий - раз в 15 с
        self.same = self.same + 1 if screen == self.prev_tapped else 0
        wait = 3 if self.same < 3 else 15
        team = self.kind_fn() in ("duo", "timer")
        if screen == "play_again":
            wait = 8 if team else 4            # три попытки, потом выходим (ниже); в команде ждём, пока ответит напарник
        if screen == "lobby" and self.prev_tapped == "lobby":
            wait = LOBBY_RETAP                 # нажали «ИГРАТЬ», а лобби осталось - ждём команду, не дёргаем
        if screen in ("lobby", "play_again") and self.too_many_kicks(now):
            return screen
        if screen in ("lobby", "play_again") and self.goal_hold(now):
            return "goal"
        if screen == "play_again" and self.again_taps >= (2 if team else 3) and now - self.again_t > (15 if team else 11):
            if now - self.last_tap > 3:            # кнопка есть, но не работает - выходим в лобби и играем оттуда
                self.log("МЕНЮ: «ИГРАТЬ СНОВА» не срабатывает - выхожу в лобби")
                self.tap(*NEXT_POS, "result_next", img)
            return screen
        if pos and now - self.last_tap > wait:
            if screen == "play_again":
                self.again_t = now if self.again_taps == 0 else self.again_t
                self.again_taps += 1
            self.tap(pos[0], pos[1], screen, img)
            self.prev_tapped = screen
        return screen


    # ---------- итоги матча: место и кубки ----------
    def results_ready(self, img, screen):
        """Читает итоги. False - стоит подождать и прочитать ещё раз, прежде чем жать кнопку."""
        final = screen in ("play_again", "result_exit")
        if screen in ("lobby", "matchmaking"):            # итоги уже закрыли
            if self.place is not None:
                self.write_result(None)
            self.place_done = True
            return True
        if screen == "spectator_exit":
            return True
        if self.place is None:
            for k, soft in ((1.5, False), (1.0, True), (1.5, True), (0.7, False)):   # на одном масштабе OCR иногда слеп
                texts = [t for t, _, _ in self.read(img, (0, 0, 950, 180), k, soft)]
                text, self.place = " ".join(texts), parse_place(texts)
                if self.place is not None or not final:
                    break
            if self.place is None and final:
                self.place_tries += 1
                if self.place_tries < 3 and self._ocr_engine() is not None:
                    return False
                self.save_place(img)
                if not self.died and self.kind_fn() == "solo" and self._ocr_engine() is not None:
                    self.place = 1                          # не погиб в одиночном столкновении -> победа
                    self.write_result(img, guess=True)
                else:
                    self.log(f"МЕСТО: не прочиталось (текст: «{text[:80]}»), снимок в debug/places/")
                self.place_done = True
                return True
        if self.place is not None and final:
            self.write_result(img)
        return True

    def save_place(self, img):
        try:
            os.makedirs(PLACE_DIR, exist_ok=True)
            cv2.imwrite(os.path.join(PLACE_DIR, time.strftime("%m%d_%H%M%S.jpg")), cv2.resize(img, (960, 540)))
            files = sorted(f for f in os.listdir(PLACE_DIR) if f.endswith(".jpg"))
            for f in files[:-20]:
                os.remove(os.path.join(PLACE_DIR, f))
        except OSError:
            pass

    def read_trophies(self, img):
        """(кубки бойца, кубки на аккаунте, изменение за матч со знаком) - чего не прочитали, то None."""
        left = [t for t, _, _ in self.read(img, (0, 160, 480, 360), 1.5)]
        right = [t for t, _, _ in self.read(img, (1500, 430, 1790, 504), 2.0)]
        br = next((v for v in map(parse_trophies, left) if v is not None), None)
        total = next((v for v in map(parse_trophies, right) if v is not None), None)
        d = None
        for t in left:
            m = re.search(r"([+\-–—])\s*(\d{1,2})(?!\d)", t)
            if m and "/" not in t:
                d = int(m.group(2)) * (1 if m.group(1) == "+" else -1)
                break
        return br, total, d

    def write_result(self, img, guess=False):
        rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "place": self.place, "brawler": self.brawler_fn()}
        if self.kind_fn() in ("duo", "timer"):       # в паре мест всего 5: второе - хорошо, четвёртое - плохо
            rec["kind"] = self.kind_fn()
        if guess:
            rec["guess"] = True
        br = total = delta = None
        if img is not None:
            br, total, delta = self.read_trophies(img)
        now = time.time()
        # надёжнее всего разница «всего кубков» с прошлым матчем; знак и число из «+8» - запасной вариант
        if total is not None:
            if self.trophies and now - self.trophies[0] < 1800 and abs(total - self.trophies[1]) <= 60:
                delta = total - self.trophies[1]
            self.trophies = (now, total)
        for k, v in (("trophies", br), ("total", total), ("delta", delta)):
            if v is not None:
                rec[k] = v
        with open(RESULTS, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        self.place, self.place_done = None, True
        with open(RESULTS, encoding="utf-8") as f:
            allr = [json.loads(l) for l in f if l.strip()]
        top4 = sum(r["place"] <= (2 if r.get("kind") == "duo" else 4) for r in allr) / len(allr)
        wins = sum(r["place"] == 1 for r in allr)
        cups = "" if delta is None else f", кубки {delta:+d}"
        cups += "" if total is None else f" (всего {total})"
        self.log(f"МЕСТО: {rec['place']}{' (не погиб - считаю победой)' if guess else ''}{cups}"
                 f"  | {len(allr)} матчей: 1-х мест {wins}, топ-4 {top4:.0%}")

    # ---------- фоновый поток: ADB медленный, бой не должен его ждать ----------
    def run_forever(self, enabled_fn):
        def loop():
            while not self.stop:
                try:
                    if enabled_fn():
                        self.step()
                    else:
                        if not self.battle_fn():
                            self.battle_since = None
                        else:
                            self.battle_since = self.battle_since or time.time()
                            self.last_battle_t = time.time()
                        # бой идёт уже 6 с (а не мелькнул боец на экране итогов) - это новый матч
                        if self.battle_since and time.time() - self.battle_since > 6:
                            if self.place is not None:
                                self.write_result(None)
                            self.place_done = False  # идёт бой - после него снова прочитаем место
                            self.place_tries, self.died = 0, False
                            if self.battle_slow_fn() and time.time() - self.screen_t < 5.0:
                                time.sleep(0.5)      # снимок экрана грузит эмулятор: в бою делаем его реже
                                continue
                        img = self.screenshot()      # всё равно следим за экраном - для блокировки клавиш
                        if img is not None:
                            sc = self.classify(img)[0]
                            self.screen = "dialog" if sc is None and self.dialog_open(img) else sc
                            self.screen_t = time.time()
                except Exception as e:
                    self.log(f"МЕНЮ: ошибка {e}")
                    self.dev = None
                time.sleep(1.5)
        threading.Thread(target=loop, daemon=True).start()

    def menu_now(self, max_age=3.0):
        """Сейчас точно меню (лобби/итоги/подбор)? Тогда никаких клавиш."""
        return (self.screen in MENU_SCREENS or self.screen == "dialog") and time.time() - self.screen_t < max_age
