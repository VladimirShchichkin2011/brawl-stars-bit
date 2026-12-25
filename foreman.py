"""Исполнитель целей командира (v6.7). Запускает его приложение, когда в чате поставлена цель.

Порядок: дождаться конца боя -> остановить бота -> лобби -> выбрать бойца -> прочитать кубки -> запустить бота
-> следить -> на цели остановить -> проверить кубки в лобби -> отчёт в чат -> следующая цель из очереди.
Нажимает только в меню и только то, что узнал (ADB). Тратит монеты и очки силы только по просьбе прокачать (account.py), гемы - никогда. Не понял экран -
ставит цель на паузу, пишет, что случилось, и складывает снимок с журналом в requests/.
"""
import json
import os
import shutil
import sys
import time
import urllib.request

import cv2
import numpy as np

import account
import cardnames
import goals
import hands
from goals import P
from menus import BADGE_CARD, NEXT_POS, SCREENS, MenuNavigator, has_prime, lobby_cups, parse_trophies

API = "http://127.0.0.1:8765"
BATTLE_WAIT = 300                          # дольше бой не идёт
QUIET = 900                                # столько секунд без нового матча - что-то не так
NO_PROGRESS = 30                           # матчей без роста кубков
CARD = {b: n.lower() for b, n in cardnames.ALL.items()}         # как бойцы подписаны в игре: все, а не только те, кем бот умеет играть
NOT_SHOWDOWN = ["захват кристаллов", "броулбол", "ограбление", "горячая зона", "награда за поимку", "нокаут", "дуэли", "подавление",
                "баскетбол", "ранговый бой"]


class Stuck(Exception):
    """Дальше сам не могу - нужна помощь."""


class Halt(Exception):
    """Попросили остановиться."""


def say(t):
    print(time.strftime("%H:%M:%S ") + t, flush=True)


def api(path, body=None):
    req = urllib.request.Request(API + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"X-BSBOT": "1", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.loads(r.read().decode())
    if d.get("error"):
        raise Stuck(f"приложение ответило ошибкой: {d['error']}")
    return d


def white(img):
    """Белые буквы на пёстром фоне -> чёрным по белому: так OCR не цепляет значки и рисунки."""
    h = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    return cv2.cvtColor(255 - ((h[:, :, 1] < 70) & (h[:, :, 2] > 170)).astype(np.uint8) * 255, cv2.COLOR_GRAY2BGR)


# во что OCR превращает русские буквы карточек: одна строка - буквы, которые он путает между собой
_LOOKS = ("aадλ", "6бg", "bвьъыъ", "rгтt", "eеё", "xжх", "3зэ", "mийшщцмwumилпnjиu", "kк", "hн", "oо0qю", "pр", "cс", "yу4ч", "fф中φ@", "яr")
_LK = {}
for _i, _g in enumerate(_LOOKS):
    for _ch in _g:
        _LK.setdefault(_ch, _g[0])
_NEAR = {frozenset(p): c for p, c in ((("a", "m"), 0.35), (("6", "b"), 0.35), (("6", "e"), 0.5), (("e", "3"), 0.5), (("h", "m"), 0.5),
                                      (("f", "p"), 0.5), (("r", "p"), 0.5), (("3", "b"), 0.5))}


def _look(t):
    return "".join(_LK.get(c, c) for c in t.lower() if c.isalnum() or c in _LK)


def _wdist(a, b):
    """Расстояние между надписями целиком: путаница похожих букв стоит дёшево. Доля от длины."""
    prev = [j * 0.8 for j in range(len(b) + 1)]
    for i, x in enumerate(a, 1):
        cur = [i * 0.8]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 0.8, cur[j - 1] + 0.8, prev[j - 1] + (0 if x == y else _NEAR.get(frozenset((x, y)), 1.0))))
        prev = cur
    return prev[-1] / max(len(a), len(b), 1)


_NAMES = [(k, _look(n)) for k, n in CARD.items()]


def which_card(text):
    """Надпись, прочитанная OCR -> (id, ошибка). Не уверены (похожа на двоих) - None."""
    s = _look(text)
    if len(s) < 2 or text.strip().isdigit():
        return None, 1.0
    D = sorted((_wdist(w, s), k) for k, w in _NAMES)
    (d, who), d2 = D[0], D[1][0]
    limit = 0.01 if len(s) <= 2 else 0.13 if len(s) == 3 else 0.27 if len(s) <= 5 else 0.32
    return (who, d) if d <= limit and d2 - d >= 0.04 else (None, d)


def is_choose(text):
    """Кнопка «ВЫБРАТЬ», а не «ЗАБРАТЬ» и не «СОБРАТЬ»."""
    s = hands.skel(text)
    d = lambda w: hands._dist(hands.skel(w), s)
    return 5 <= len(s) <= 10 and d("выбрать") <= 0.29 and d("выбрать") < min(d("забрать"), d("собрать"), d("убрать"))


class Foreman:
    def __init__(self, nav=None, api_fn=api, sleep=time.sleep):
        self.nav = nav or MenuNavigator(say)
        self.nav.save_shots = False
        self.eyes = hands.Eyes()
        self.api, self.sleep, self.boot = api_fn, sleep, None

    # ---------- состояние ----------
    def goal(self):
        return goals.load()["active"]

    def put(self, text=None, **kw):
        d = goals.load()
        if d["active"] is not None:
            if "status" in kw and d["active"]["status"] == "stopping" and kw["status"] in goals.RUN:
                raise Halt                             # попросили остановиться, пока мы были заняты
            d["active"].update(kw)
        if text:
            say(text)
            goals.news(d, text)
        goals.save(d)

    def check(self):
        g = self.goal()
        a = goals.asked()
        if g is not None and a:
            self.put(status="stopping", after=a)
            goals.clear_ask()
            raise Halt
        if g is None or g["status"] in ("stopping", "paused"):
            raise Halt
        return g

    # ---------- экран ----------
    def shot(self):
        for _ in range(5):
            img = self.nav.screenshot()
            if img is not None:
                return img
            self.sleep(2)
        raise Stuck("не вижу игру: BlueStacks закрыт или игра не запущена")

    def words(self, img):
        self.eyes.engine = self.nav._ocr_engine()
        if self.eyes.engine is None:
            raise Stuck("нет OCR - не могу читать экран")
        return self.eyes.texts(img)

    def tap(self, x, y, what):
        hands.lock(60)                          # пока нажимаем мы, бот в меню ничего не трогает
        say(f"нажал «{what}» ({x}, {y})")
        self.nav.dev.click(int(x), int(y))
        self.nav.last_tap = time.time()

    def go_lobby(self, limit=150):
        """Дойти до лобби с любого экрана меню. В бою ждём его конца."""
        t0, backs, unknown, mid, before = time.time(), 0, 0, 0, None
        self.nav.popups = 0
        while time.time() - t0 < limit:
            hands.lock(40)
            img = self.shot()
            now = time.time()
            scr = self.nav.classify(img)[0]
            if scr == "lobby":
                return img
            if scr in ("spectator_exit",):
                self.tap(*SCREENS[scr][2], "Выйти")
            elif scr == "matchmaking":
                self.tap(175, 968, "Выйти из подбора")
            elif scr is None and self.in_fight(img):
                limit = max(limit, now - t0 + 90)       # всё-таки начался бой - ждём, пока кончится
                unknown = 0
            elif self.nav.next_button(img):
                self.tap(*NEXT_POS, "Далее / Выйти")
            elif self.nav.handle_reload(img, now) or self.nav.handle_gift(img, now) or self.nav.handle_popup(img, now):
                pass
            elif backs and self.nav.tap_outside(img, now):
                pass                                    # «Назад» уже нажимали, а окно висит - нажимаем мимо него
            else:
                unknown += 1
                same = before is not None and hands.sig_dist(before, hands.signature(img)) < 12
                if (same or mid) and mid < 25 and unknown >= 6 and self.press_on(img):
                    mid, unknown = mid + 1, 5           # «Назад» не помог - похоже, открываются награды
                    limit = max(limit, now - t0 + 60)
                elif unknown >= (3 if self.nav.dimmed(img) else 8) and backs < 4:          # дали экрану загрузиться - теперь «Назад»
                    say("незнакомый экран - нажал «Назад»")
                    before = hands.signature(img)
                    self.nav.dev.keyevent(4)
                    backs, unknown = backs + 1, 5
            self.sleep(2.0)
        raise Stuck("не смог выйти в лобби")

    def press_on(self, img):
        """Награды после матча открываются нажатием в середину, а «Назад» они не слушают."""
        T = self.words(img)
        go = next((t for t in hands.russian(img, T) if min(account.near(c, t["text"].upper()) for c in ("ПРОДОЛЖИТЬ", "ДАЛЕЕ", "ВПЕРЕД", "ПОНЯТНО", *account.CLAIM)) <= 0.2), None)
        if go and hands.check_tap(T, go["x"], go["y"]) is None:
            self.tap(go["x"], go["y"], go["text"])
            return True
        if hands.check_tap(T, 960, 600) is None and not self.nav.dimmed(img):
            self.tap(960, 600, "дальше")
            return True
        return False

    def in_fight(self, img):
        """Надпись «Осталось бойцов / команд» слева сверху."""
        return any(hands._dist(hands.skel("осталось"), hands.skel(t)) <= 0.26 for t, _, _ in self.nav.read(img, (0, 0, 700, 90), 1.0))

    def cups_here(self, img=None):
        """Кубки выбранного бойца в лобби: одно и то же число два раза подряд."""
        prev = None
        for _ in range(5):
            img = self.shot() if img is None else img
            c = lobby_cups(self.nav, img)
            if c is not None and c == prev:
                return c
            prev, img = c, None
            self.sleep(1.0)
        return None

    def wrong_mode(self, img):
        """Название режима в лобби, если это точно не столкновение."""
        names = [t for k in (1.0, 0.75, 1.5) for t, _, _ in self.nav.read(img, (840, 935, 1420, 1000), k)]
        near = lambda w, t: hands._dist(hands.skel(w), hands.skel(t))
        own = [cardnames.text(g) for g in cardnames.groups(img[935:1000, 840:1420], 0, 18, 48)]      # своё чтение: OCR русских букв не знает
        if any(near("столкновение", t) <= 0.34 for t in names) or any(
                near("столкновение", w[i:i + 12]) <= 0.25 for w, _ in own for i in range(max(1, len(w) - 11))):
            return None
        for t in names:
            for w in NOT_SHOWDOWN:
                if len(t) >= 5 and near(w, t) <= 0.3:
                    return w.upper()
        sure = [w for w, d in own if len(w) >= 5 and d < 0.2]
        return " ".join(sure) or None

    # ---------- выбор бойца ----------
    def cards(self, img):
        """Карточки бойцов на экране: {id: {"x", "y", "right", "open", "err"}}. Имена читаем сами (cardnames.py)."""
        return cardnames.cards(img)

    @staticmethod
    def framed(img, x, y):
        """Белая рамка вокруг карточки с именем в точке (x, y) - этот боец сейчас выбран."""
        x, y = int(x), int(y)
        part = img[min(1079, y + 40):min(1080, y + 78), max(0, x - 200):x + 40]
        if part.shape[0] < 10 or part.shape[1] < 100:
            return False
        return bool((part.min(axis=2) > 200).mean(axis=1).max() > 0.75)

    def card_open(self, img, brawler):
        """Экран бойца: {"right": это он, "btn": кнопка «ВЫБРАТЬ», "cups": число, "prime": прайм уже есть} или None."""
        T = self.words(img)
        btn = next((t for t in T if is_choose(t["text"]) and t["y"] > 850), None)
        if btn is None:
            return None
        # имя стоит вместе с названием облика («СЕВЕРЯНИН БУЛЛ», «ЭДГАР В МАСКЕ») - ищем его среди слов заголовка
        N = cardnames.title(img)
        head = [t["text"] for t in T if t["x"] < 760 and 120 < t["y"] < 340]
        for h in head:
            for w in [h] + h.split():
                b, d = which_card(w)
                if b and len(w) >= 4:
                    N.setdefault(b, d + 0.1)
        right = True if brawler in N else False if N and min(N.values()) < 0.15 else None      # None - имени в заголовке не видно
        cups = next((v for v in (parse_trophies(t) for k in (1.5, 1.0) for t, _, _ in self.nav.read(img, (130, 400, 430, 505), k)) if v is not None), None)
        near = next((t["text"] for t in T if t is not btn and hands.is_forbidden(t["text"])
                     and abs(t["x"] - btn["x"]) < (t["w"] + btn["w"]) / 2 + 15 and abs(t["y"] - btn["y"]) < (t["h"] + btn["h"]) / 2 + 15), None)
        return {"right": right, "btn": btn, "cups": cups, "prime": has_prime(img, BADGE_CARD), "near": near, "who": min(N, key=N.get) if N else None}

    def primes_on_card(self, img, c):
        """Сколько праймов у бойца: белая цифра в значке слева внизу карточки. До прайма там рыжий кубок. -> число или None"""
        x, y = int(c["right"] - 320), int(c["y"] + 30)
        if x < 40:
            return None
        cr = img[y - 32:y + 32, x - 34:x + 34]
        if cr.shape[:2] != (64, 68):
            return None
        h = cv2.cvtColor(cr, cv2.COLOR_BGR2HSV)
        m = ((h[..., 1] < 60) & (h[..., 2] > 190)).astype(np.uint8)
        _, _, S, _ = cv2.connectedComponentsWithStats(m)
        d = sorted(tuple(int(v) for v in s) for s in S[1:] if 18 <= s[3] <= 28 and 6 <= s[2] <= 24 and 10 <= s[1] <= 30 and 8 <= s[0] <= 48)
        if not d:
            orange = ((h[..., 0] > 5) & (h[..., 0] < 22) & (h[..., 1] > 150) & (h[..., 2] > 120)).mean()
            return 0 if orange > 0.07 else None
        if len(d) == 1 and d[0][2] <= 13:
            return 1                                    # узкая палочка - единица, для неё OCR не нужен
        x1, x2, y1, y2 = d[0][0] - 3, d[-1][0] + d[-1][2] + 3, min(q[1] for q in d) - 3, max(q[1] + q[3] for q in d) + 3
        pic = 255 - m[max(0, y1):y2, max(0, x1):x2] * 255
        pic = cv2.copyMakeBorder(cv2.resize(pic, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC), 12, 12, 16, 16, cv2.BORDER_CONSTANT, value=255)
        eng = self.nav._ocr_engine()
        rec = getattr(eng, "text_recognizer", None) or getattr(eng, "text_rec", None)
        try:
            res = rec([cv2.cvtColor(pic, cv2.COLOR_GRAY2BGR)])[0]
            t = str(res[0][0]).strip()
        except Exception:
            return None
        return int(t) if t.isdigit() and len(t) == len(d) and int(t) > 0 else None

    def primes(self, brawler):
        """Сходить в список бойцов и посмотреть, сколько у этого праймов."""
        self.open_list()
        img, c = self.find(brawler)
        p = self.primes_on_card(img, c)
        self.nav.dev.keyevent(4)
        self.sleep(1.5)
        self.go_lobby(60)
        return p

    def total(self, g, shown, primes=None):
        """Полные кубки. В игре после каждого прайма счёт идёт с нуля: «340» при двух праймах - это 2340."""
        est = goals.estimate(g) if g.get("base") else None
        t = goals.align(shown, est) if est is not None else None
        if t is not None:
            return t
        if primes is None:
            primes = self.primes(g["brawler"])
        if primes is None:
            if has_prime(self.shot()):
                raise Stuck("вижу, что прайм у бойца уже есть, но не смог прочитать, сколько их")
            primes = 0
        return primes * goals.PRIME + shown

    def list_shot(self, want=None):
        """Снимок списка, когда он перестал ехать: карточки два раза подряд на одних местах."""
        prev, img, C = None, None, {}
        for _ in range(5):
            img = self.shot()
            C = self.cards(img)
            if prev is not None and set(C) == set(prev) and all(abs(C[b]["x"] - prev[b]["x"]) < 6 for b in C):
                break
            prev = C
            self.sleep(0.35)
        self.trail = (getattr(self, "trail", []) + [cv2.resize(img, (960, 540), interpolation=cv2.INTER_AREA)])[-40:]
        return img, C

    def open_list(self):
        """Лобби -> список бойцов. Нажатие может не сработать (игра задумалась), поэтому до трёх попыток."""
        for i in range(3):
            self.tap(*((92, 497), (103, 515), (75, 480))[i], "БОЙЦЫ")
            for _ in range(4):
                self.sleep(1.5)
                img = self.shot()
                if self.nav.classify(img)[0] == "lobby":
                    continue
                if len(self.cards(img)) >= 2:
                    return self.list_shot()
            self.go_lobby(60)
        raise Stuck("нажал «БОЙЦЫ» три раза, но список бойцов не открылся")

    def find(self, brawler):
        """Список открыт -> карточка бойца (img, карточка). Листаем вперёд, потом на всякий случай ещё раз с начала."""
        up = CARD[brawler].upper()
        t0, met = time.time(), set()
        img, C = self.list_shot()
        for turn in (1, 2):
            same, seen = 0, None
            for _ in range(40):
                self.check()
                hands.lock(60)
                met |= set(C)
                c = C.get(brawler)
                if c is not None and not c["open"]:
                    raise Stuck(f"{up} у тебя ещё не открыт: его карточка в разделе «Неразблокированные». Покупать бойцов я не буду")
                if c is not None and 200 < c["right"] < 1800:
                    return img, c
                key = {b: round(v["x"] / 12) for b, v in C.items()}
                same = same + 1 if key == seen else 0
                if same >= 2 or time.time() - t0 > 170:       # дальше не листается
                    break
                if c is None and C and not any(v["open"] for v in C.values()) and turn == 1:
                    break                                     # пошли одни закрытые, среди открытых его не было
                seen = key
                # маленький сдвиг, если карточка видна у самого края, иначе почти на экран
                self.nav.dev.swipe(1300, 456, 1300 - (350 if c is not None else 800 if turn == 1 else 550), 456, 0.6)
                self.sleep(0.9)
                img, C = self.list_shot()
            if turn == 1:
                say(f"{up} пока не нашёл, видел {len(met)} бойцов - возвращаюсь в начало списка и смотрю ещё раз")
                for _ in range(14):
                    before = {b: round(v["x"] / 12) for b, v in C.items()}
                    self.nav.dev.swipe(450, 456, 1650, 456, 0.35)
                    self.sleep(0.7)
                    img = self.shot()
                    C = self.cards(img)
                    if C and before == {b: round(v["x"] / 12) for b, v in C.items()}:
                        break
                img, C = self.list_shot()
        raise Stuck(f"просмотрел весь список ({len(met)} бойцов) и не нашёл в нём {up}")

    def select(self, brawler):
        """Лобби -> БОЙЦЫ -> карточка -> ВЫБРАТЬ -> лобби -> проверка, что стоит именно он. -> {"cups", "prime"}"""
        if brawler not in CARD:
            raise Stuck("не знаю, как этот боец подписан в игре")
        up = CARD[brawler].upper()
        self.trail = []
        self.open_list()
        img, c = self.find(brawler)
        primes = self.primes_on_card(img, c)
        if self.framed(img, c["x"], c["y"]):
            say(f"{up} и так выбран")
        self.tap(c["right"] - 130, c["y"] - 80, up)
        card = None
        for _ in range(5):
            self.sleep(1.5)
            card = self.card_open(self.shot(), brawler)
            if card:
                break
        if card is None:
            raise Stuck(f"нажал на карточку {up}, но не вижу экран с кнопкой «ВЫБРАТЬ»")
        if card["right"] is False:
            raise Stuck(f"нажал на карточку {up}, а открылся другой боец" + (f" ({CARD[card['who']].upper()})" if card["who"] else ""))
        if card["near"]:
            raise Stuck(f"вплотную к «ВЫБРАТЬ» стоит «{card['near']}», нажимать не стал")
        self.tap(card["btn"]["x"], card["btn"]["y"], "ВЫБРАТЬ")
        self.sleep(2.0)
        img = self.go_lobby(60)
        # не верим нажатию: в лобби должны стоять те же кубки и тот же значок, что на карточке этого бойца. В событиях
        # (например, «Мегаёлка») кубков в лобби нет - тогда смотрим, вокруг кого в списке белая рамка
        got, prime = self.cups_here(img), has_prime(self.shot())
        if card["right"] and None not in (got, card["cups"]) and got == card["cups"] and prime == card["prime"]:
            say(f"проверил: в лобби {up}, кубков {got}")
            return {"cups": got, "prime": prime, "primes": primes}
        if not self.framed_in_list(brawler):
            raise Stuck(f"нажал «ВЫБРАТЬ» у {up}, но в списке бойцов белая рамка стоит не вокруг него - выбран кто-то другой")
        say(f"проверил по рамке в списке: выбран {up}, кубков {card['cups']}")
        return {"cups": card["cups"], "prime": card["prime"], "primes": primes}

    def framed_in_list(self, brawler):
        self.open_list()
        img, c = self.find(brawler)
        ok = self.framed(img, c["x"], c["y"])
        self.nav.dev.keyevent(4)
        self.sleep(1.5)
        self.go_lobby(60)
        return ok

    # ---------- бот ----------
    def bot_running(self):
        st = self.api("/api/state")
        self.boot = self.boot or st.get("boot")
        if st.get("boot") != self.boot:                # приложение перезапустили - цель теперь ведёт оно
            say("приложение перезапущено - выхожу")
            raise SystemExit
        return bool(st.get("bot", {}).get("running"))

    def in_battle(self):
        st = goals.jload(P("status.json"), {})
        try:
            return bool(st.get("in_battle")) and time.time() - os.path.getmtime(P("status.json")) < 6
        except OSError:
            return False

    def stop_bot(self):
        """Доиграть бой и выключить бота."""
        t0 = time.time()
        if not self.bot_running():
            return
        while time.time() - t0 < BATTLE_WAIT and self.in_battle():
            self.sleep(2)
        # дать боту записать итоги матча: он читает их с экрана, а новый бой не начнёт (goals.hold)
        self.sleep(12 if time.time() - t0 > 3 else 1)
        self.api("/api/bot/stop", {"by": "goal"})
        self.sleep(1.5)

    def start_bot(self, g):
        self.api("/api/brawler", {"brawler": g["brawler"]})
        self.api("/api/config", {"max_matches": 0} | ({"mode": g["mode"]} if g.get("mode") else {}))
        hands.unlock()
        r = self.api("/api/bot/start", {"version": g.get("version") or "", "yolo": g.get("yolo") or "", "by": "goal"})
        if not r.get("ok") and "уже" not in str(r.get("msg")):
            raise Stuck(f"бот не запустился: {r.get('msg')}")

    def left_by_user(self):
        """Бота выключили клавишей F9 - это просьба остановиться, а не поломка."""
        try:
            with open(P("bot_log.txt"), encoding="utf-8", errors="replace") as f:
                return any("F9 - выход" in l for l in f.read().splitlines()[-4:])
        except OSError:
            return False

    # ---------- цель ----------
    def prepare(self, g):
        """Лобби, нужный боец, точка отсчёта по кубкам."""
        names = self.api("/api/state")["brawlers"]
        nm = next((b["name"] for b in names if b["id"] == g["brawler"]), g["brawler"])
        self.stop_bot()
        img = self.go_lobby()
        wrong = self.wrong_mode(img)
        if wrong:
            raise Stuck(f"в лобби стоит режим «{wrong}», а я умею только столкновение. Выбери столкновение и напиши «продолжи».")
        primes = None
        if not g.get("selected"):
            self.put(status="select")
            primes = self.select(g["brawler"])["primes"]
            img = self.shot()
            self.put(selected=True)
        c = self.cups_here(img)
        if g.get("endless"):
            return self.prepare_endless(nm, c, primes)
        if c is None:
            raise Stuck("не смог прочитать кубки бойца в лобби")
        g = self.check()
        c = self.total(g, c, primes)
        if g.get("more") and not g["target"]:             # «ещё 200» - теперь знаем, от какого числа считать
            self.put(target=c + g["more"])
            g = self.check()
        if g.get("first") is None and c >= g["target"]:
            self.put(first=c, started=time.time(), already=True)
            return True
        kw = {"base": {"t": time.time(), "cups": c}}
        if g.get("first") is None:
            kw |= {"first": c, "started": time.time(), "mark": {"n": 0, "best": c}, "old": self.old_settings()}
        self.put(**kw)
        if c >= g["target"]:
            return True
        self.put(f"{nm}: сейчас {c} кубков, до цели {g['target'] - c}. Начинаю играть.", status="push")
        self.start_bot(self.goal())
        return False

    def prepare_endless(self, nm, c, primes):
        """Пуш без остановки: кубки нужны только для статистики. Не прочитались - играем и без них."""
        g, kw = self.check(), {}
        try:
            c = self.total(g, c, primes) if c is not None and (primes is not None or g.get("base")) else None
        except Stuck:
            c = None
        if c is not None:
            kw = {"base": {"t": time.time(), "cups": c}} | ({} if g.get("first") is not None else {"first": c})
        again = bool(g.get("started"))
        if not again:
            kw |= {"started": time.time(), "old": self.old_settings()}
        self.put(None if again else f"{nm}: пушу без остановки. Закончу, только когда напишешь «стоп».", status="push", **kw)
        self.start_bot(self.goal())
        return False

    @staticmethod
    def old_settings():
        c = goals.jload(P("config.json"), {})
        return {"max_matches": c.get("max_matches", 0), "mode": c.get("mode", "auto")}

    def push(self):
        """Следить за игрой. True - кубков уже достаточно."""
        quiet_t, seen, restarts, freezes = time.time(), None, 0, 0
        while True:
            g = self.check()
            s = goals.summary(g)
            if s["matches"] != seen or self.in_battle():
                if seen is not None and s["matches"] != seen:
                    restarts = freezes = 0
                    say(f"матч {s['matches']}: кубков {s['cups']}, цель: {goals.aim(g)}")
                seen, quiet_t = s["matches"], time.time()
            if not g.get("endless") and not g.get("base"):
                self.stop_bot()                         # пушили без остановки, а теперь назвали число: сначала узнаем кубки
                self.put(status="start")
                return False
            if not g.get("endless") and s["cups"] is not None and s["cups"] >= g["target"]:
                return True
            m = g.get("mark") or {"n": 0, "best": s["cups"]}
            if g.get("endless"):
                pass                                    # сколько набрал и растут ли кубки - не важно, играем дальше
            elif s["cups"] is not None and (m["best"] is None or s["cups"] > m["best"]):
                self.put(mark={"n": s["matches"], "best": s["cups"]})
            elif s["matches"] - m["n"] >= NO_PROGRESS:
                if g.get("changed"):
                    raise Stuck(f"{NO_PROGRESS * 2} матчей без роста кубков ({s['cups']}), смена тактики не помогла")
                mode = "auto" if goals.jload(P("config.json"), {}).get("mode") == "defensive" else "defensive"
                self.api("/api/config", {"mode": mode})
                self.put(f"{NO_PROGRESS} матчей кубки не растут (сейчас {s['cups']}). Меняю тактику на "
                         + ("осторожную." if mode == "defensive" else "обычную."), changed=True, mode=mode, mark={"n": s["matches"], "best": m["best"]})
            if not self.bot_running():
                if self.left_by_user():
                    self.put("Бота выключили клавишей F9, поставил цель на паузу. Напиши «продолжи», когда можно.", status="paused", why="бота выключили (F9)")
                    raise Halt
                restarts += 1
                if restarts > 3:
                    raise Stuck("бот падает сразу после запуска")
                say("бот не работает - запускаю снова")
                self.start_bot(g)
                self.sleep(20)
            elif time.time() - quiet_t > QUIET:
                freezes += 1
                if freezes > 1:
                    raise Stuck("полчаса нет ни одного нового матча")
                self.request("15 минут без матчей, перезапускаю бота")
                self.stop_bot()
                self.go_lobby()
                self.start_bot(g)
                quiet_t = time.time()
            self.sleep(3)

    def request(self, why):
        """Заявка: снимок, журнал и цель - по ней можно разобраться, что пошло не так."""
        d = P(os.path.join("requests", time.strftime("%m%d_%H%M%S")))
        try:
            os.makedirs(d, exist_ok=True)
            goals.jsave(os.path.join(d, "goal.json"), {"why": why, "goal": self.goal(), "status": goals.jload(P("status.json"), {})})
            for f in ("bot_log.txt", "app_goal_out.txt"):
                if os.path.exists(P(f)):
                    with open(P(f), encoding="utf-8", errors="replace") as src, open(os.path.join(d, f), "w", encoding="utf-8") as dst:
                        dst.write("\n".join(src.read().splitlines()[-400:]))
            img = self.nav.screenshot()
            if img is not None:
                cv2.imwrite(os.path.join(d, "screen.jpg"), img)
            for i, p in enumerate(getattr(self, "trail", [])):      # что видел, пока листал список
                cv2.imwrite(os.path.join(d, f"list_{i:02}.jpg"), p)
            for old in sorted(os.listdir(P("requests")))[:-20]:
                shutil.rmtree(P(os.path.join("requests", old)), ignore_errors=True)
        except Exception as e:
            say(f"заявку сохранить не вышло: {e}")
        return os.path.basename(d)

    def restore(self, g):
        if g.get("old"):
            self.api("/api/config", g["old"])

    def close(self, status, text):
        """Закрыть цель с отчётом и взять следующую из очереди. -> есть ли следующая."""
        d = goals.load()
        g = d["active"]
        s = goals.summary(g)
        goals.news(d, text)
        say(text)
        d["history"].append(dict(g, status=status, ended=time.time(), result=s))
        d["active"] = d["queue"].pop(0) if d["queue"] else None
        if d["active"]:
            d["active"].update(status="start", version=g.get("version"), yolo=g.get("yolo"))
        goals.save(d)
        self.restore(g)
        return d["active"] is not None

    def report(self, g, cups):
        s = goals.summary(g)
        names = {b["id"]: b["name"] for b in self.api("/api/state")["brawlers"]}
        nm, h = names.get(g["brawler"], g["brawler"]), s["minutes"]
        if g.get("already"):
            now = f"{g['first']} кубков" + (f" (в игре это {goals.primes(g['first'])})" if g["first"] >= goals.PRIME else "")
            return f"Пушить нечего: на бойце {nm} уже {now}, а цель была {g['target']}. Назови число больше. Боец выбран."
        got = "" if g.get("first") is None else f" Было {g['first']}, набрал {cups - g['first']:+d}."
        prime = goals.title(g["target"])
        got += f" В игре это {goals.primes(cups)}." if cups >= goals.PRIME else ""
        body = f" Матчей: {s['matches']}, побед: {s['wins']}, удачных мест: {s['good']}. Времени ушло: {h // 60} ч {h % 60} мин." if s["matches"] else ""
        return f"{prime}! {nm}: {cups} кубков.{got}{body}"

    def run_goal(self):
        while True:
            g = self.check()
            if self.prepare(g) or self.push():
                self.put(status="finish")
                self.stop_bot()
                img = self.go_lobby()
                est = goals.estimate(self.goal())
                g = self.goal()
                if g.get("already"):
                    return self.close("done", self.report(g, g["first"]))
                c = self.cups_here(img)
                c = self.total(g, c) if c is not None else None
                if c is not None and c < g["target"]:      # счёт разошёлся с игрой - верим игре и играем дальше
                    self.put(f"Проверил в лобби: на самом деле {c} кубков, осталось {g['target'] - c}. Продолжаю.", status="start")
                    continue
                text = self.report(self.goal(), c if c is not None else est)
                return self.close("done", text + ("" if c is not None else " Число в лобби не прочиталось, это по моему счёту."))

    def halted(self):
        """Попросили остановиться: выключить бота и закрыть цель или поставить её на паузу."""
        g = self.goal()
        if g is None:
            return
        if g["status"] == "stopping":
            self.stop_bot()
            g = self.goal()
            s = goals.summary(g)
            if g.get("after") == "cancel":
                self.restore(g)
                d = goals.load()
                d["history"].append(dict(g, status="cancelled", ended=time.time(), result=s))
                d["active"], d["queue"] = None, []
                goals.news(d, f"Остановился. Матчей сыграл {s['matches']}, побед {s['wins']}." + (f" Кубков было {g['first']}, стало {s['cups']}." if None not in (g.get("first"), s["cups"]) else "")
                           if g.get("endless") else f"Остановился, цель снял. Кубков: {s['cups'] if s['cups'] is not None else 'не знаю'}, матчей сыграл {s['matches']}.")
                goals.save(d)
            else:
                self.put("Пауза, бот выключен. Напиши «продолжи», когда можно.", status="paused", why="ты попросил", selected=False)

    def run(self):
        goals.clear_ask()
        last, fails = 0, 0
        while True:
            try:
                more = self.run_goal()
                self.collect()
                if not more:
                    return
            except Halt:
                self.halted()
                return
            except Exception as e:
                why = str(e) if isinstance(e, Stuck) else f"ошибка {type(e).__name__}: {e}"
                rid = self.request(why)
                try:
                    self.stop_bot()
                except Exception as e2:
                    say(f"бота остановить не вышло: {e2}")
                g = self.goal()
                if g is None:
                    return
                n = goals.summary(g)["matches"]
                if g.get("endless") and n:
                    # без остановки - значит, без остановки: подождать и попробовать снова, а не стоять до утра
                    fails = 1 if n > last else fails + 1
                    last = max(n, last)
                    if fails <= 8:
                        say(f"{why} - попробую снова через {fails} мин ({fails}-й раз)")
                        try:
                            self.put(status="start", selected=False)
                            for _ in range(fails * 12):
                                self.check()
                                self.sleep(5)
                            continue
                        except Halt:
                            self.halted()
                            return
                manual = " Можешь сам выбрать этого бойца в игре и написать «продолжи, боец выбран»." if g["status"] == "select" else ""
                self.put(f"Остановился: {why}.".replace("..", ".") + manual + f" Снимок и журнал лежат в requests/{rid}.", status="paused", why=why)
                return
            finally:
                hands.unlock()


    # ---------- разовые дела для агента (agent.py) ----------
    def once_select(self, brawler):
        self.check = lambda: None
        self.stop_bot()
        self.go_lobby()
        r = self.select(brawler)
        plays = os.path.exists(P(os.path.join("presets", brawler + ".json")))
        if plays:
            self.api("/api/brawler", {"brawler": brawler})
        p = r["primes"] if r["primes"] is not None else 1 if r["prime"] else 0
        return {"ok": True, "brawler": brawler, "cups": None if r["cups"] is None else r["cups"] + p * goals.PRIME, "primes": p, "checked": True, "plays": plays}

    def save_strange(self, img, why):
        """Экран, которого не знаем: снимок в debug/rewards, чтобы потом научить."""
        try:
            d = P(os.path.join("debug", "rewards"))
            os.makedirs(d, exist_ok=True)
            cv2.imwrite(os.path.join(d, f"{time.strftime('%m%d_%H%M%S')}_{why}.jpg"), img)
            for old in sorted(os.listdir(d))[:-40]:
                os.remove(os.path.join(d, old))
        except OSError:
            pass

    def collect(self):
        """Цель закрыта - по дороге забираем накопившиеся награды. Не вышло - не беда, цель уже выполнена."""
        try:
            r = account.Keeper(self, say).rewards()
            say(r["text"])
            if r["got"]:
                d = goals.load()
                goals.news(d, r["text"])
                goals.save(d)
        except Exception as e:
            say(f"награды собрать не вышло: {type(e).__name__}: {e}")

    def once_account(self, what, *a):
        """Награды или прокачка по просьбе из чата."""
        self.check = lambda: None
        self.stop_bot()
        self.trail = []
        k = account.Keeper(self, say)
        return k.rewards() if what == "--rewards" else k.upgrade(a[0], a[1], int(a[2]))

    def once_open(self, place):
        """Открыть место в меню и прочитать, что там написано."""
        self.check = lambda: None
        self.stop_bot()
        self.go_lobby()
        if place == "list":
            self.open_list()
        elif place != "lobby":
            self.tap(*{"pass": account.PASS, "road": account.ROAD, "quests": account.QUESTS, "daily": account.DAILY}[place], place)
            self.sleep(4)
        return self.once_look()

    def once_look(self):
        img = self.shot()
        scr = self.nav.classify(img)[0]
        r = {"ok": True, "screen": {"lobby": "лобби", "matchmaking": "подбор игроков", "play_again": "итоги матча", "result_exit": "итоги матча",
                                    "spectator_exit": "погиб, смотрит чужой бой"}.get(scr, "другой экран")}
        if scr == "lobby":
            prime = has_prime(img)
            r |= {"cups_after_prime" if prime else "cups": self.cups_here(img), "prime": prime}
        r["texts"] = [t["text"] for t in hands.russian(img, self.words(img))][:40]
        return r


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) > 1:                          # разовое дело: ответ - последняя строка, JSON
        try:
            f = Foreman()
            cmd, rest = sys.argv[1], sys.argv[2:]
            r = (f.once_select(rest[0]) if cmd == "--select" else f.once_account(cmd, *rest) if cmd in ("--rewards", "--upgrade")
                 else f.once_open(rest[0]) if cmd == "--open" else f.once_look())
        except Exception as e:
            r = {"ok": False, "error": str(e) if isinstance(e, (Stuck, account.Refuse)) else f"{type(e).__name__}: {e}"}
            if sys.argv[1] in ("--select", "--upgrade", "--rewards"):
                r["request"] = f.request(r["error"]) if "f" in globals() else None
        finally:
            hands.unlock()
        print(json.dumps(r, ensure_ascii=False))
        sys.exit(0)
    Foreman().run()
