"""Имена на карточках бойцов: читаем их сами, по буквам. OCR без русского языка часть имён не видит вовсе («БУЛЛ»).
Надпись белая, шрифт всегда один: выделяем буквы и сравниваем с образцами (glyphs.npz), а потом - со списком всех
бойцов игры. Поэтому узнаём любого, даже того, которого бот ещё не умеет играть."""
import os
import re

import cv2
import numpy as np

# все бойцы игры на 23.12.2026: id -> как подписан на карточке
ALL = {"shelly": "Шелли", "nita": "Нита", "colt": "Кольт", "bull": "Булл", "brock": "Брок", "el_primo": "Эль Примо", "barley": "Барли",
       "poco": "Поко", "rosa": "Роза", "jessie": "Джесси", "dynamike": "Динамайк", "tick": "Тик", "8bit": "8-Бит", "rico": "Рико",
       "darryl": "Дэррил", "penny": "Пенни", "carl": "Карл", "jacky": "Джеки", "gus": "Гас", "bo": "Бо", "emz": "Эмз", "stu": "Сту",
       "piper": "Пайпер", "pam": "Пэм", "frank": "Фрэнк", "bibi": "Биби", "bea": "Беа", "nani": "Нани", "edgar": "Эдгар",
       "griff": "Грифф", "grom": "Гром", "bonnie": "Бонни", "gale": "Гэйл", "colette": "Колетт", "belle": "Белль", "ash": "Эш",
       "lola": "Лола", "sam": "Сэм", "mandy": "Мэнди", "maisie": "Мэйси", "hank": "Хэнк", "pearl": "Перл", "larry_lawrie": "Ларри и Лори",
       "angelo": "Анджело", "berry": "Берри", "shade": "Шейд", "meeple": "Мипл", "trunk": "Транк", "bolt": "Болт", "mortis": "Мортис",
       "tara": "Тара", "gene": "Джин", "max": "Макс", "mr_p": "Мистер П.", "sprout": "Спраут", "byron": "Байрон", "squeak": "Скуик",
       "lou": "Лу", "ruffs": "Гавс", "buzz": "Базз", "fang": "Фэнг", "eve": "Ева", "janet": "Джанет", "otis": "Отис", "buster": "Бастер",
       "gray": "Грей", "r_t": "R-T", "willow": "Виллоу", "doug": "Даг", "chuck": "Чак", "charlie": "Чарли", "mico": "Мико",
       "melodie": "Мелоди", "lily": "Лили", "clancy": "Клэнси", "moe": "Мо", "juju": "Джуджу", "ollie": "Олли", "lumi": "Луми",
       "finx": "Финкс", "jae_yong": "Джэ Ён", "alli": "Алли", "mina": "Мина", "ziggy": "Зигги", "gigi": "Джиджи", "glowy": "Глоуи",
       "najia": "Наджия", "damian": "Дамиан", "starr_nova": "Старр Нова", "wendy": "Венди", "vince": "Винс", "cosmo": "Космо",
       "ruby": "Руби", "rey": "Рэй", "spike": "Спайк", "crow": "Ворон", "leon": "Леон", "sandy": "Сэнди", "amber": "Амбер", "meg": "Мэг",
       "surge": "Вольт", "chester": "Честер", "cordelius": "Корделиус", "kit": "Кит", "draco": "Драко", "kenji": "Кэндзи",
       "pierce": "Пирс", "nori": "Нори", "thunder_frogs": "Громожабы", "kaze": "Кадзэ", "sirius": "Сириус"}
SIZE = 24
_T = None


def spell(name):
    """Имя -> буквы, как они лежат на картинке: точка и дефис не буквы, «Ы» - это два отдельных знака."""
    return re.sub(r"[^А-ЯЁA-Z0-9|]", "", name.upper()).replace("Ы", "Ь|")


def shape(m):
    ys, xs = np.where(m > 0)
    c = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1].astype(np.float32)
    v = cv2.resize(c, (SIZE, SIZE), interpolation=cv2.INTER_AREA).ravel()
    v = v - v.mean()
    return v / (np.linalg.norm(v) + 1e-6), float(np.log(c.shape[1] / c.shape[0]))


def templates():
    global _T
    if _T is None:
        d = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "glyphs.npz"))
        _T = {"ch": [str(c) for c in d["ch"]], "v": d["v"].astype(np.float32) / 100, "a": d["a"].astype(np.float32)}
        _T["v"] /= np.linalg.norm(_T["v"], axis=1, keepdims=True) + 1e-6
    return _T


def groups(img, y0=200, lo=17, hi=42):
    """Белые надписи: [[(x, y, w, h, маска буквы), ...], ...] слева направо."""
    h = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    m = ((h[..., 1] < 75) & (h[..., 2] > 190)).astype(np.uint8)
    m[:y0] = 0
    n, L, S, _ = cv2.connectedComponentsWithStats(m, connectivity=4)
    big, small = [], []
    for i in range(1, n):
        x, y, w, hh, a = S[i]
        if lo <= hh <= hi and 4 <= w <= hi * 1.5 and a > 0.2 * w * hh:
            big.append((x, y, w, hh, i))
        elif 2 <= hh < lo and 3 <= w <= hi and a > 6:
            small.append((x, y, w, hh, i))
    big.sort()
    out = []
    for c in big:
        for g in out:
            q = g[-1]
            if abs(c[1] + c[3] - q[1] - q[3]) <= 0.24 * q[3] and -4 <= c[0] - q[0] - q[2] <= 1.1 * q[3] and 0.72 < c[3] / q[3] < 1.45:
                g.append(c)
                break
        else:
            out.append([c])
    res = []
    for g in out:
        if len(g) < 2:
            continue
        r = []
        for x, y, w, hh, i in g:
            ids = [i] + [s[4] for s in small if s[1] + s[3] <= y + 4 and y - s[1] < 0.55 * hh            # галочка «Й», точки «Ё»
                         and s[0] >= x - 3 and s[0] + s[2] <= x + w + 3]
            top = min([y] + [int(S[k][1]) for k in ids])
            r.append((int(x), int(y), int(w), int(hh), np.isin(L[top:y + hh, x:x + w], ids).astype(np.uint8)))
        res.append(r)
    return res


def costs(g):
    """Насколько каждая буква надписи не похожа на каждую букву алфавита: [{буква: 0..1}, ...]"""
    T, out = templates(), []
    for c in g:
        v, a = shape(c[4])
        s = T["v"] @ v - 0.45 * np.abs(T["a"] - a)
        d = {}
        for ch, q in zip(T["ch"], s):
            d[ch] = min(d.get(ch, 1.0), float(1 - max(0.0, q)))
        out.append(d)
    return out


def distance(C, word):
    """Надпись против имени целиком: лишняя или потерянная буква стоит дорого."""
    prev = [0.7 * j for j in range(len(word) + 1)]
    for i, d in enumerate(C, 1):
        cur = [0.7 * i]
        for j, ch in enumerate(word, 1):
            cur.append(min(prev[j] + 0.7, cur[j - 1] + 0.7, prev[j - 1] + d.get(ch, 1.0)))
        prev = cur
    return prev[-1] / max(len(C), len(word))


def who(g, extra=None):
    """Надпись -> (id, ошибка, отрыв от второго) или (None, ошибка, отрыв)."""
    C = costs(g)
    words = {**ALL, **(extra or {})}
    D = sorted((distance(C, spell(n)), b) for b, n in words.items())
    d, b = D[0]
    gap = D[1][0] - d
    return (b if d < 0.36 and gap > 0.05 else None), d, gap


def text(g):
    """Надпись буква за буквой, без словаря -> (текст, средняя ошибка)."""
    C = costs(g)
    best = [min(d.items(), key=lambda q: q[1]) for d in C]
    return "".join(c for c, _ in best).replace("Ь|", "Ы"), sum(q for _, q in best) / len(best)


def is_open(img, right, top):
    """Боец открыт? Закрытые карточки (их продают за гемы) почти чёрные. right, top - правый и верхний край имени."""
    c = img[max(0, top - 170):max(1, top - 20), max(0, right - 330):right + 5]
    return c.size > 0 and float((c.max(axis=2) > 140).mean()) > 0.08


def cards(img):
    """Карточки на экране списка: {id: {"x", "y" - середина имени, "right", "open", "err"}}"""
    out = {}
    for g in groups(img):
        if g[0][0] < 45 or g[-1][0] + g[-1][2] > img.shape[1] - 12:
            continue                                       # имя обрезано краем экрана: «ЭЛЬ ПРИ|МО» - это не МО
        b, d, _ = who(g)
        if b is None or (b in out and out[b]["err"] <= d):
            continue
        right, top = g[-1][0] + g[-1][2], g[0][1]
        out[b] = {"x": (g[0][0] + right) / 2, "y": top + g[0][3] / 2, "right": right, "open": is_open(img, right, top), "err": d}
    return out


def title(img):
    """Кто на экране бойца: имя в заголовке слева сверху (вместе с названием облика, строка чуть наклонена) -> {id: ошибка}"""
    c, out = img[110:345, 110:800], {}
    h, w = c.shape[:2]
    for a in (-4.0, -2.5, -5.5):
        r = cv2.warpAffine(c, cv2.getRotationMatrix2D((w / 2, h / 2), a, 1.0), (w, h), flags=cv2.INTER_CUBIC)
        for g in groups(r, 0, 26, 78):
            for q in split(g):
                b, d, _ = who(q)
                if b and d < out.get(b, 0.3):
                    out[b] = d
    return out


def split(g):
    """Строка -> слова (по пробелам) и сама строка целиком."""
    words, cur = [], [g[0]]
    for p, c in zip(g, g[1:]):
        if c[0] - p[0] - p[2] > 0.28 * p[3]:
            words.append(cur)
            cur = []
        cur.append(c)
    words.append(cur)
    return [g] + [q for q in words if len(q) >= 2] if len(words) > 1 else [g]


# ---------------- имена в сообщениях ----------------
_SPECIAL = {"el_primo": r"примо|el ?primo", "larry_lawrie": r"лар?и|лори|lar?y", "mr_p": r"мистер(а|у|ом)? ?п(и|и\b)?|mr\.? ?p", "8bit": r"8 ?-? ?бит(а|у|ом|е)?|восьмибит\w*|8 ?-? ?bit",
            "r_t": r"r ?-? ?t|ар ?-? ?ти|р ?-? ?т", "jae_yong": r"дже ?-? ?ен(а|у|ом|е)?|jae ?-?yong", "starr_nova": r"стар ?нов(а|у|ы|е|ой)|star ?nova",
            "thunder_frogs": r"громожаб(а|ы|у|е|ой|ам|ами)?|thunder ?frogs", "gus": r"гас(а|у|ом|е|ик|ику|ика)?|gus", "squeak": r"скуик(а|у|ом|е)?|сквик(а|у|ом|е)?|squeak",
            "surge": r"вольт(а|у|ом|е)?|сердж(а|у|ем|е)?|surge", "willow": r"вилоу|уилоу|wilow", "maisie": r"мейси|maisie"}


def _plain(t):
    t = t.lower().replace("ё", "е").replace("э", "е")
    return re.sub(r"([а-яa-z])\1+", r"\1", t)              # «була» и «булла», «шели» и «шелли» - одно и то же


def _pattern(b, name):
    if b in _SPECIAL:
        return _SPECIAL[b]
    n, en = _plain(name), _plain(b.replace("_", " "))
    if n[-1] in "ая" and len(n) > 2:
        n = n[:-1] + "(а|я|у|ю|ы|и|е|ой|ей)"
    elif n[-1] == "й":
        n = n[:-1] + "(й|я|ю|ем|е)"
    elif n[-1] == "ь":
        n = n[:-1] + "(ь|и|ью|я|ю|ем|е)"
    elif n[-1] not in "аеиоуыюя" and len(n) > 2:
        n += "(а|у|ом|ем|е|ы)?"
    return n + "|" + en


_RX = {b: re.compile(r"(?<![\w-])(?:" + _pattern(b, n) + r")(?![\w])") for b, n in ALL.items()}


def mentioned(message):
    """Каких бойцов назвали в сообщении (любых из игры, с окончаниями и мелкими ошибками)."""
    t, raw = _plain(message), message.lower()
    out = [b for b, r in _RX.items() if r.search(t)]
    if "bea" not in out and re.search(r"\bбе(а|я|ю|у|е|и|ей|ой)\b", raw):
        out.append("bea")                                  # «Бея, бее, беей» - так её тоже зовут
    if "berry" in out and not re.search(r"берр|berry", raw):
        out.remove("berry")                                # «бери ворона» - это не Берри
    if "max" in out and not re.search(r"макс(а|у|ом|е)?(?![\w.])(?! *(ур|сил|урон|кубк))|\bmax\b", raw):
        out.remove("max")                                  # «макс. уровень»
    return out
