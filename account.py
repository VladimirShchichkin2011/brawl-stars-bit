"""Дела аккаунта (v6.9): собрать готовые награды и прокачать бойца. Работает руками исполнителя (foreman.py) по меню игры.

Главное правило: тратим ТОЛЬКО монеты и очки силы и только когда владелец попросил прокачать. Гемы и настоящие деньги -
никогда: кнопка траты нажимается, лишь если на ней нарисованы монеты (или очки силы), цена из известного списка, хватает
баланса, а после нажатия баланс уменьшился ровно на цену. Магазин не открываем вовсе.
"""
import re

import cv2
import numpy as np

import cardnames
import hands

# кнопки лобби (1920x1080)
PASS, ROAD, DAILY, QUESTS, HOME = (118, 932), (436, 65), (1813, 593), (407, 980), (1836, 51)
LEVEL_COINS = {20, 35, 75, 140, 290, 480, 800, 1250, 1875, 2800}
ITEM_COINS = {"gadget": {1000}, "star": {2000}, "gear": {1000, 1500, 2000}, "hyper": {5000}}
TABS = {"gadget": (792, 269), "gear": (1020, 269), "star": (1246, 269), "hyper": (1658, 269)}
SLOTS = {"gadget": [(1056, 517), (1274, 517)], "star": [(1056, 517), (1274, 517)], "hyper": [None],
         "gear": [(1028, 486), (1215, 486), (1402, 486), (1122, 597), (1308, 597), (1495, 597)]}
NAMES = {"gadget": "гаджет", "star": "звёздная сила", "gear": "снаряжение", "hyper": "гиперзаряд", "level": "уровень силы"}
CLAIM = ["ЗАБРАТЬ", "ПОЛУЧИТЬ", "СОБРАТЬ", "ЗАБРАТЬВСЕ", "ПОЛУЧИТЬВСЕ"]


class Refuse(Exception):
    """Нельзя или не вышло: текст - для владельца."""


class Poor(Refuse):
    """Просто не хватает монет или очков силы."""


def near(word, text):
    """Доля ошибок между словами целиком (0 - одинаковые)."""
    a, b = word, text
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, y in enumerate(b, 1):
            q.append(min(p[j] + 1, q[-1] + 1, p[j - 1] + (x != y)))
        p = q
    return p[-1] / max(len(a), len(b), 1)


def ru_words(img):
    """Русские надписи заглавными: [{"text", "x", "y", "w", "h"}] - каждое слово отдельно."""
    out = []
    for g in cardnames.groups(img, 0, 16, 70):
        parts = cardnames.split(g)
        for q in parts[1:] or [g]:
            t, d = cardnames.text(q)
            if d < 0.24 and len(t) >= 2:
                x0, x1 = q[0][0], q[-1][0] + q[-1][2]
                out.append({"text": t, "x": (x0 + x1) // 2, "y": q[0][1] + q[0][3] // 2, "w": x1 - x0, "h": q[0][3]})
    return out


def has(words, word, box=None, limit=0.25):
    for t in words:
        if near(word, t["text"]) <= limit and (box is None or box[0] <= t["x"] <= box[2] and box[1] <= t["y"] <= box[3]):
            return t
    return None


def hsv(img, x1, y1, x2, y2):
    c = img[max(0, int(y1)):int(y2), max(0, int(x1)):int(x2)]
    return cv2.cvtColor(c, cv2.COLOR_BGR2HSV) if c.size else np.zeros((1, 1, 3), np.uint8)


def share(h, h1, h2, s=140, v=120):
    return float(((h[..., 0] >= h1) & (h[..., 0] <= h2) & (h[..., 1] >= s) & (h[..., 2] >= v)).mean())


def tick(img, x, y):
    """Зелёная галочка «забрано»."""
    return share(hsv(img, x - 34, y - 32, x + 34, y + 32), 45, 70, 170, 110) > 0.12


def runs(row, lo, hi):
    out, s = [], None
    for i, v in enumerate(list(row) + [False]):
        if v and s is None:
            s = i
        elif not v and s is not None:
            if lo <= i - s <= hi:
                out.append((s + i) // 2)
            s = None
    return out


def button(img, y1=880, y2=1010, x1=900, x2=1500):
    """Большая кнопка цены -> (цвет, x, y, w, h): "green" - хватает, "blue" - не хватает. Или None."""
    h = hsv(img, x1, y1, x2, y2)
    for color, a, b in (("green", 48, 72),):
        m = ((h[..., 0] >= a) & (h[..., 0] <= b) & (h[..., 1] > 180) & (h[..., 2] > 120)).astype(np.uint8)
        n, _, S, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)))
        for i in range(1, n):
            x, y, w, hh, area = S[i]
            if w > 220 and hh > 60 and area > 0.5 * w * hh:
                return color, x1 + x + w // 2, y1 + y + hh // 2, int(w), int(hh)
    return None


class Keeper:
    def __init__(self, f, say):
        self.f, self.say, self.log = f, say, []

    # ---------- чтение ----------
    def numbers(self, img, box, k=1.0):
        out = []
        for t, x, y in sorted(self.f.nav.read(img, box, k), key=lambda q: q[1]):
            t = re.sub(r"(?<=\d)[ .,](?=\d{3}\b)", "", t)
            out += [int(n) for n in re.findall(r"\d+", t)]
        return out

    def balance(self, img, where):
        """{"coins", "pp"} со строки сверху: на экране бойца обе валюты, на экране вещей - только монеты."""
        n = self.numbers(img, (1330, 10, 1750, 75) if where == "card" else (1540, 10, 1750, 75))
        if where == "card":
            return {"pp": n[0], "coins": n[1]} if len(n) == 2 else None
        return {"coins": n[0]} if len(n) == 1 else None

    def steady(self, where, tries=8):
        """Баланс, который два раза подряд один и тот же (после покупки цифры бегут)."""
        prev = None
        for _ in range(tries):
            b = self.balance(self.f.shot(), where)
            if b is not None and b == prev:
                return b
            prev = b
            self.f.sleep(0.8)
        return None

    def purse(self, img):
        """Лобби: очки силы, монеты, гемы (каждое число читаем отдельно)."""
        out = {}
        for key, box in (("очки силы", (1150, 15, 1345, 70)), ("монеты", (1400, 15, 1545, 70)), ("гемы", (1640, 15, 1740, 70))):
            n = self.numbers(img, box)
            if len(n) == 1:
                out[key] = n[0]
        return out

    def money_screen(self, img):
        """Предлагают платить? (магазин, цены в деньгах)"""
        T = self.f.words(img)
        return any(hands.is_money(t["text"]) for t in T) or has(ru_words(img), "МАГАЗИН", (150, 0, 600, 120)) is not None

    # ---------- прокачка ----------
    def open_card(self, brawler):
        f, up = self.f, cardnames.ALL[brawler].upper()
        f.open_list()
        _, c = f.find(brawler)
        f.tap(c["right"] - 130, c["y"] - 80, up)
        for _ in range(5):
            f.sleep(1.5)
            card = f.card_open(f.shot(), brawler)
            if card:
                if card["right"] is not True:
                    raise Refuse(f"открыл карточку, но не уверен, что это {up}. Монеты не тратил")
                return
        raise Refuse(f"карточка {up} не открылась")

    def spend(self, x, y, price, where, what, again=None):
        """Нажать кнопку траты и проверить, что ушла ровно эта цена. again() -> кнопка подтверждения, если появилось окно."""
        before = self.steady(where)
        if before is None:
            raise Refuse("не смог прочитать баланс, поэтому не тратил")
        if any(before.get(k, 10 ** 9) < v for k, v in price.items()):
            raise Refuse(f"{what}: не хватает. Нужно {self.cost(price)}, есть {self.cost(before)}")
        self.f.tap(x, y, f"{what} за {self.cost(price)}")
        self.f.sleep(1.8)
        pos = again() if again else None
        if pos:
            self.f.tap(*pos, "подтверждение")
        for _ in range(8):
            self.f.sleep(1.5)
            b = self.steady(where, 4)
            if b is not None and b != before:
                got = {k: before[k] - b[k] for k in b}
                if got != {k: price.get(k, 0) for k in b}:
                    raise Refuse(f"{what}: списалось {self.cost(got)}, а ждал {self.cost(price)}. Остановился, проверь сам")
                self.log.append(f"{what} за {self.cost(price)}")
                return b
            if b is None:                               # поздравление или анимация поверх экрана
                self.f.tap(960, 1040, "дальше")
        raise Refuse(f"{what}: нажал, но баланс не изменился. Похоже, не купилось")

    @staticmethod
    def cost(p):
        return " и ".join(f"{p[k]} {n}" for k, n in (("pp", "очков силы"), ("coins", "монет")) if k in p)

    def level_price(self, img, box):
        """На кнопке очки силы (розовый значок) и монеты (оранжевый) -> {"pp", "coins"} или None."""
        n, h = self.numbers(img, box), hsv(img, *box)
        if len(n) != 2 or n[1] not in LEVEL_COINS or share(h, 8, 22, 170, 170) < 0.01 or share(h, 150, 172, 120, 150) < 0.01:
            return None
        return {"pp": n[0], "coins": n[1]}

    def level_up(self, target=11):
        """Экран бойца: поднимать уровень силы, пока хватает. -> последний уровень"""
        lv = None
        for _ in range(11):
            img = self.f.shot()
            n = self.numbers(img, (1360, 520, 1460, 610))
            lv = n[0] if len(n) == 1 and 1 <= n[0] <= 11 else lv
            if lv is None:
                raise Refuse("не прочитал уровень силы")
            if lv >= min(11, target):
                return lv
            price = self.level_price(img, (1408, 925, 1848, 1022))
            if price is None:
                raise Refuse(f"не разобрал цену следующего уровня (сейчас {lv})")
            btn = button(img, 905, 1030, 1395, 1865)
            if not btn:
                raise Refuse(f"на уровень {lv + 1} не хватает: нужно {self.cost(price)}, есть {self.cost(self.balance(img, 'card') or {})}")

            def confirm():
                im = self.f.shot()
                p, b, W = self.level_price(im, (1246, 940, 1690, 1033)), button(im, 915, 1045, 1230, 1710), ru_words(im)
                if p != price or not b or not has(W, "УРОВЕНЬ", (300, 80, 1500, 190)):
                    raise Refuse("окно подтверждения выглядит не так, как я знаю. Ничего не потратил")
                return b[1], b[2]
            self.spend(btn[1], btn[2], price, "card", f"{lv + 1}-й уровень силы", confirm)
            for _ in range(6):                          # вернулись на экран бойца
                self.f.sleep(1.2)
                n = self.numbers(self.f.shot(), (1360, 520, 1460, 610))
                if n == [lv + 1]:
                    break
            lv += 1
        return lv

    @staticmethod
    def owned(img, x, y):
        """Вещь куплена? Закрытые значки почти чёрные."""
        h = hsv(img, x - 60, y - 60, x + 60, y + 60)
        return float(((h[..., 2] > 150) & (h[..., 1] > 120)).mean()) > 0.31

    def items(self, kind, limit=1):
        """Экран вещей: купить до limit закрытых вещей вида kind. -> сколько купил"""
        f, bought = self.f, 0
        f.tap(*TABS[kind], NAMES[kind])
        f.sleep(1.5)
        for pos in SLOTS[kind]:
            if bought >= limit:
                break
            img = f.shot()
            if pos is not None:
                if self.owned(img, *pos):
                    continue
                f.tap(*pos, f"{NAMES[kind]}: описание")
                f.sleep(1.3)
                img = f.shot()
            btn = button(img)
            n = [v for v in self.numbers(img, (900, 890, 1500, 1000)) if v in ITEM_COINS[kind]]
            if len(n) != 1:
                if kind == "hyper":
                    raise Refuse("гиперзаряд уже куплен или ещё закрыт (нужна 11-я сила)")
                continue
            if not btn:
                raise Poor(f"{NAMES[kind]}: не хватает монет. Нужно {n[0]}, есть {self.cost(self.balance(img, 'items') or {})}")
            if share(hsv(img, btn[1] - btn[3] // 2, btn[2] - btn[4] // 2, btn[1], btn[2] + btn[4] // 2), 5, 22, 170, 170) < 0.03:
                raise Refuse(f"{NAMES[kind]}: на кнопке не монеты, не нажимал")

            def confirm(price=n[0]):
                """Если игра переспрашивает - подтверждаем только ту же цену в монетах."""
                im = f.shot()
                b = button(im, 600, 1045, 600, 1720)
                if b and self.numbers(im, (b[1] - b[3] // 2, b[2] - b[4] // 2, b[1] + b[3] // 2, b[2] + b[4] // 2)) == [price] and abs(b[2] - btn[2]) > 25:
                    return b[1], b[2]
                return None
            self.spend(btn[1], btn[2], {"coins": n[0]}, "items", NAMES[kind], confirm)
            bought += 1
        return bought

    def upgrade(self, brawler, what="all", target=11):
        """what: level, gadget, star, gear, hyper или all (уровень -> первый гаджет и звёздная сила -> гиперзаряд -> снаряжение)."""
        nm, note, poor = cardnames.ALL[brawler], "", []
        self.f.go_lobby()
        self.open_card(brawler)
        try:
            lv = self.level_up(target) if what in ("level", "all") else None
            if what != "level":
                self.f.tap(1453, 339, "вещи бойца")
                self.f.sleep(2.0)
                img = self.f.shot()
                if not has(ru_words(img), "РОВАТЬ") and self.balance(img, "items") is None:
                    raise Refuse("экран гаджетов не открылся")
                if what == "all":
                    for kind in ("gadget", "star", "hyper", "gear"):
                        self.f.tap(*TABS[kind], NAMES[kind])
                        self.f.sleep(1.3)
                        img = self.f.shot()
                        have = sum(self.owned(img, *p) for p in SLOTS[kind] if p)
                        need = {"gadget": 1, "star": 1, "gear": 2, "hyper": 1}[kind] - have
                        if kind == "hyper" and not button(img) and not self.hyper_price(img):
                            continue                    # уже куплен или закрыт
                        if need > 0:
                            try:
                                self.items(kind, need)
                            except Poor as e:           # на это не хватило, а на что подешевле - может хватить
                                poor.append(str(e))
                    note = "; ".join(poor)
                elif not self.items(what):
                    raise Refuse(f"{NAMES[what]}: покупать нечего - либо всё уже есть, либо откроется на более высоком уровне силы")
            elif lv is not None and not self.log:
                note = f"у бойца уже {lv}-й уровень силы"
        except Refuse as e:
            note = str(e)
        self.f.go_lobby()
        text = f"{nm}: " + (", ".join(self.log) + "." if self.log else "ничего не купил.")
        if note:
            text += f" На остальное: {note.rstrip('.')}." if self.log else f" {note[0].upper() + note[1:].rstrip('.')}."
        return {"ok": bool(self.log), "done": self.log, "text": text} | ({} if self.log else {"error": text})

    def hyper_price(self, img):
        return any(v in ITEM_COINS["hyper"] for v in self.numbers(img, (900, 890, 1500, 1000)))

    # ---------- награды ----------
    def where(self, img):
        """На каком экране с наградами стоим."""
        W = ru_words(img)
        if has(W, "ПУТЬ", (150, 0, 700, 100)):
            return "road"
        if has(W, "СЕЗОН", (380, 0, 700, 100)):
            return "pass"
        if has(W, "КВЕСТЫ", (200, 0, 520, 110)):
            return "quests"
        if has(W, "СЛУЧАЙНОГО", (60, 230, 640, 480)) or has(W, "РАЗБЛОКИРОВК", (60, 230, 640, 480), 0.3):
            return "starr"
        if self.f.nav.classify(img)[0] == "lobby":
            return "lobby"
        return None

    def through(self, home, what):
        """После нажатия на награду: досмотреть открытие (коробки и звёзды открываются нажатиями в середину) и вернуться.
        -> сколько раз видели чужой экран (0 - награда ничего не показала)."""
        f, calm, away = self.f, 0, 0
        for i in range(45):
            f.sleep(1.1)
            img = f.shot()
            w = self.where(img)
            if w in (home, "lobby"):
                calm += 1
                if calm >= 2:
                    return away
                continue
            calm, away = 0, away + 1
            go = next((t for t in ru_words(img) if min(near(c, t["text"]) for c in ("ПРОДОЛЖИТЬ", "ДАЛЕЕ", "ПОНЯТНО", *CLAIM)) <= 0.2), None)
            if go and not self.price_near(img, go):     # новый скин и подобное: кнопка вместо нажатия в середину
                f.tap(go["x"], go["y"], go["text"])
                continue
            if self.money_screen(img):
                f.save_strange(img, "money")
                f.nav.dev.keyevent(4)
                raise Refuse(f"{what}: игра показала экран оплаты, закрыл его")
            f.tap(960, 560, "открываю награду")
        f.save_strange(f.shot(), "reward")
        raise Refuse(f"{what}: не понял экран, вышел. Снимок сохранил")

    def claim_buttons(self, img, home, what):
        """Кнопки «ЗАБРАТЬ» / «ПОЛУЧИТЬ» без цены рядом. -> сколько забрал"""
        got = 0
        for _ in range(12):
            b = next((t for t in ru_words(img) if min(near(c, t["text"]) for c in CLAIM) <= 0.2), None)
            if b is None or self.price_near(img, b):
                return got
            place = lambda i: hands.signature(i[max(0, b["y"] - 330):b["y"] - 40, max(0, b["x"] - 130):b["x"] + 130]) if b["y"] > 120 else None
            old = place(img)
            self.f.tap(b["x"], b["y"], b["text"])
            away = self.through(home, what)
            img = self.f.shot()
            stays = any(abs(t["x"] - b["x"]) < 25 and abs(t["y"] - b["y"]) < 25 and near(b["text"], t["text"]) <= 0.2 for t in ru_words(img))
            # кнопка на том же месте - это либо следующая награда (дорога подвинулась), либо не забралось: смотрим, сменилась ли картинка
            if stays and not away and (old is None or hands.sig_dist(old, place(img)) < 8):
                self.f.save_strange(img, home)
                return got
            got += 1
        return got

    def price_near(self, img, b):
        """Рядом с кнопкой число (вдруг цена)? Цифры внутри самой надписи не в счёт: OCR читает «ЗАБРАТЬ» как «3A6PATb»."""
        for t, _, _ in self.f.nav.read(img, (b["x"] - 200, b["y"] - 70, b["x"] + 200, b["y"] + 80), 1.0):
            if sum(c.isdigit() for c in t) and sum(c.isalpha() for c in t) < 3:
                return True
        return False

    def nodes(self, img, kind):
        """Дошли, но галочки нет -> [(куда нажать)]. Ещё: что видно на экране (чтобы понять, что листать некуда)."""
        out, seen = [], []
        if kind == "pass":
            h = hsv(img, 0, 664, 1920, 672)
            y = ((h[..., 0] > 14) & (h[..., 0] < 32) & (h[..., 1] > 150) & (h[..., 2] > 190)).mean(axis=0) > 0.6
            # жёлтая плашка «30 гемов» стоит сразу за последним взятым уровнем: всё, что правее неё, ещё не наше
            top = hsv(img, 0, 662, 1920, 667)
            wide = np.convolve(((top[..., 0] > 14) & (top[..., 0] < 34) & (top[..., 1] > 120) & (top[..., 2] > 170)).mean(axis=0) > 0.4, np.ones(90), "valid") > 82
            end = int(np.argmax(wide)) if wide.any() else 1920
            for cx in runs(y, 24, 74):
                if cx > end - 20:
                    break
                if not 760 <= cx <= 1700:
                    continue
                if share(hsv(img, cx - 130, 664, cx - 65, 712), 40, 80, 120, 90) > 0.15:
                    continue                                # зелёный гем: это кнопка «открыть уровень за гемы», а не уровень
                seen.append(cx)
                if not tick(img, cx - 117, 754):
                    out.append((cx - 25, 850))
                lock = hsv(img, cx - 125, 200, cx - 75, 255)            # замок: платный ряд закрыт
                if float(((lock[..., 1] < 60) & (lock[..., 2] > 200)).mean()) < 0.2 and not tick(img, cx - 98, 230):
                    out.append((cx + 11, 400))
        else:
            h = hsv(img, 0, 648, 1920, 656)
            y = ((h[..., 0] > 8) & (h[..., 0] < 28) & (h[..., 1] > 170) & (h[..., 2] > 200)).mean(axis=0) > 0.6
            for cx in runs(y, 40, 150):
                if not 160 <= cx <= 1760:
                    continue
                seen.append(cx)
                if not tick(img, cx, 611):
                    out.append((cx, 510))
        return out, seen

    def track(self, kind, pages):
        """Бравл Пасс или дорога кубков: забрать всё, до чего дошли."""
        f, got, miss, last = self.f, 0, 0, None
        nm = {"pass": "Бравл Пасс", "road": "дорога кубков"}[kind]
        for _ in range(pages):
            img = f.shot()
            if self.where(img) != kind:
                break
            got += self.claim_buttons(img, kind, nm)
            for _ in range(8 if kind == "pass" else 0):      # на дороге кубков всё готовое подписано «ЗАБРАТЬ», гадать не надо
                img = f.shot()
                todo, seen = self.nodes(img, kind)
                if not todo or miss >= 2:
                    break
                f.tap(*todo[0], f"{nm}: награда")
                self.through(kind, nm)
                after, _ = self.nodes(f.shot(), kind)
                if len(after) < len(todo):
                    got += 1
                else:
                    miss += 1                           # нажал, а галочка не появилась
                    f.save_strange(f.shot(), kind)
            sig = hands.signature(img[200:880, 700:1700])
            if last is not None and hands.sig_dist(sig, last) < 1.5:
                break                                   # дальше не листается
            last = sig
            f.nav.dev.swipe(900, 300 if kind == "pass" else 200, 1600, 300 if kind == "pass" else 200, 0.5)
            f.sleep(1.3)
        return got

    def starr(self):
        """Дорога старр: кредитов набралось на бойца - открываем. Гемами не добираем."""
        f = self.f
        f.open_list()
        for _ in range(4):
            f.nav.dev.swipe(500, 456, 1700, 456, 0.35)
            f.sleep(0.6)
        f.tap(422, 269, "дорога старр")
        for _ in range(4):
            f.sleep(1.5)
            img = f.shot()
            if self.where(img) == "starr":
                break
        else:
            raise Refuse("дорога старр не открылась")
        have, need = self.credits(img)
        if have < need:
            return 0, f"до нового бойца не хватает кредитов: {need - have} ({have} из {need})"
        if self.numbers(img, (120, 830, 500, 975)):
            f.save_strange(img, "starr")
            raise Refuse("дорога старр: кредитов хватает, но на кнопке бойца есть цена, поэтому не нажимал")
        f.tap(305, 915, "открыть бойца")
        self.through("starr", "дорога старр")
        if self.credits(f.shot())[0] >= have:
            raise Refuse("дорога старр: нажал, но кредиты не списались, боец не открылся")
        return 1, "открыл нового бойца"

    def credits(self, img):
        """Дорога старр: «1746 / 1900» -> (1746, 1900)."""
        n = self.numbers(img, (90, 480, 480, 600))
        if len(n) != 2 or n[1] < 100:
            raise Refuse("дорога старр: не прочитал кредиты")
        return n[0], n[1]

    def timer(self, img):
        """Ежедневная серия: на первой карточке идёт отсчёт («23ч. 47м.») - сегодняшняя награда уже взята."""
        return any(re.search(r"\d+\s*[4чuyмmM]", t) for t, _, _ in self.f.nav.read(img, (530, 320, 840, 380), 1.0))

    def daily(self):
        f, img = self.f, self.f.shot()
        if self.where(img) == "lobby":
            raise Refuse("ежедневная серия не открылась")
        if self.timer(img):
            f.tap(1802, 191, "закрыть")
            return 0
        f.tap(660, 600, "награда дня")
        for i in range(25):
            f.sleep(1.2)
            img = f.shot()
            if self.timer(img):                         # отсчёт пошёл - вот теперь точно забрали
                f.tap(1802, 191, "закрыть")
                return 1
            if self.where(img) == "lobby":
                f.tap(*DAILY, "ежедневная серия: проверяю")
                f.sleep(3)
                img = f.shot()
                ok = self.where(img) != "lobby" and self.timer(img)
                f.go_lobby()
                if ok:
                    return 1
                break
            if self.money_screen(img):
                break
            f.tap(960, 1000, "дальше")
        f.save_strange(img, "daily")
        raise Refuse("ежедневная серия: не понял, забралась ли награда")

    def rewards(self):
        """Обойти все места с бесплатными наградами. -> отчёт"""
        f, done, notes = self.f, [], []
        img = f.go_lobby()
        start = self.purse(img)

        def place(nm, spot, work):
            try:
                if spot:
                    f.go_lobby()
                    f.tap(*spot, nm)
                    f.sleep(3.5)
                n, note = work()
                if n:
                    done.append(f"{nm}: {n}" if note is None else f"{nm}: {note}")
                elif note:
                    notes.append(f"{nm}: {note}")
            except Refuse as e:
                notes.append(str(e))
            except Exception as e:                      # одно место сломалось - остальные всё равно обойдём
                notes.append(f"{nm}: {e if type(e).__name__ == 'Stuck' else type(e).__name__}")
                if type(e).__name__ == "Halt":
                    raise
        place("ежедневная серия", DAILY, lambda: (self.daily(), None))
        place("квесты", QUESTS, lambda: (self.claim_buttons(f.shot(), "quests", "квесты"), None))
        place("Бравл Пасс", PASS, lambda: (self.track("pass", 16), None))
        place("дорога кубков", ROAD, lambda: (self.track("road", 8), None))
        place("дорога старр", None, lambda: (f.go_lobby(), self.starr())[1])
        img = f.go_lobby()
        end = self.purse(img)
        gain = [f"{k} {end[k] - start[k]:+d}" for k in end if k in start and end[k] != start[k]]
        text = ("Забрал награды: " + "; ".join(done) + "." if done else "Обошёл Бравл Пасс, дорогу кубков, дорогу старр, квесты и ежедневную серию: "
                "готовых наград сейчас нет.")
        if gain:
            text += " Баланс: " + ", ".join(gain) + "."
        if notes:
            text += " " + "; ".join(n[0].upper() + n[1:] for n in notes) + "."
        return {"ok": True, "got": len(done), "text": text}
