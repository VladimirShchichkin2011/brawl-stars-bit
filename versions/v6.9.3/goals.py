"""Цели командира (v6.7): что понять из фразы, где хранить, сколько кубков уже набрано.

Файлы (в папке бота): goals.json - активная цель, очередь, история, новости для чата; lobby.json - кубки бойца,
которые бот прочитал в лобби. Здесь только расчёты и разбор фраз - без игры и сети, поэтому модуль одинаково
нужен приложению (чат), исполнителю foreman.py и самому боту (вовремя остановиться, menus.py).
"""
import json
import os
import re
import time

ROOT = os.environ.get("BS_ROOT") or os.path.dirname(os.path.abspath(__file__))
P = lambda n: os.path.join(ROOT, n)
GOALS, LOBBY, RESULTS, CMD = P("goals.json"), P("lobby.json"), P("results.jsonl"), P("goal_cmd.json")
PRIME = 1000                              # каждая тысяча кубков на бойце - ещё один прайм; после него игра показывает кубки с нуля
# все числа в целях - ПОЛНЫЕ кубки: два прайма и 340 на экране - это 2340
RUN = ("start", "select", "push", "finish")          # цель выполняется
OPEN = RUN + ("proposed", "paused", "stopping")      # цель ещё не закрыта

# как бойца называют в чате (по-русски с окончаниями и по-английски)
ALIASES = {
    "gus": r"\bгас(а|у|ом|е|ику|ика)?\b|\bgus\b",
    "el_primo": r"\bпримо\b|\bel ?primo\b",
    "shelly": r"\bшелл?и\b|\bshelly\b",
    "edgar": r"\bэдгар(а|у|ом|е)?\b|\bedgar\b",
    "jacky": r"\bдже[кк]{1,2}и\b|\bjacky\b",
    "frank": r"\bфр[эе]нк(а|у|ом|е)?\b|\bfrank\b",
    "bea": r"\bбе(а|я|ю|у|е|и|ей|ой)\b|\bbea\b",
    "bull": r"\bбулл?(а|у|ом|е|я|ю|ем)?\b|\bbull\b",
}
CLASS_WORDS = {"assassin": r"убийц|асс?асс?ин", "tank": r"\bтанк", "marksman": r"снайпер", "damage": r"дамаг|\bдд\b",
               "artillery": r"артил", "control": r"контрол", "support": r"поддерж|сапп?орт"}
PUSH = r"запуш|пушни|\bпуш|апни|\bапай|подними|\bнабей|набери|довед|прайм|\bдо\s*\d{3,4}\b"
ASK = r"\bсколько|\bкогда|\bпочему|\bзачем|\bкак(?!-)\b|\bчто\b|\bкто\b"


def jload(p, default):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def jsave(p, d):
    tmp = f"{p}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    for i in range(20):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:           # Windows: файл в этот миг читают
            time.sleep(0.05)
    os.replace(tmp, p)


def load():
    d = jload(GOALS, {})
    return {"active": d.get("active"), "queue": d.get("queue") or [], "history": d.get("history") or [], "news": d.get("news") or []}


def save(d):
    d["history"], d["news"] = d["history"][-50:], d["news"][-40:]
    jsave(GOALS, d)


def ask_stop(what):
    """Просьба исполнителю: "pause" или "cancel". Отдельный файл - чтобы двое не писали в goals.json одновременно."""
    jsave(CMD, {"cmd": what, "t": time.time()})


def asked():
    return jload(CMD, {}).get("cmd")


def clear_ask():
    try:
        os.remove(CMD)
    except OSError:
        pass


def news(d, text):
    """Сообщение командира: приложение покажет его в чате."""
    d["news"].append({"id": (d["news"][-1]["id"] + 1) if d["news"] else 1, "t": time.strftime("%Y-%m-%d %H:%M:%S"), "text": text})


def new_goal(brawler, target=PRIME, more=None, endless=False):
    """target - до скольки кубков. more - «ещё столько-то»: цель посчитает исполнитель, когда увидит кубки в игре.
    endless - играть без остановки, пока владелец не скажет «стоп»: кубки ни на что не влияют."""
    return {"brawler": brawler, "target": 0 if more or endless else int(target), "more": more, "endless": endless, "kind": "showdown", "status": "proposed", "created": time.time()}


def aim(g):
    """Цель словами: «1500 кубков», «ещё 200 кубков», «без остановки»."""
    if g.get("endless"):
        return "без остановки"
    return f"ещё {g['more']} кубков" if g.get("more") and not g["target"] else f"{g['target']} кубков"


def primes(n):
    """Полные кубки -> как это выглядит в игре: 1340 -> «1 прайм и ещё 340»."""
    p, r = divmod(n, PRIME)
    w = "прайм" if p % 10 == 1 and p % 100 != 11 else "прайма" if p % 10 in (2, 3, 4) and p % 100 not in (12, 13, 14) else "праймов"
    return f"{p} {w} и ещё {r}" if p else str(r)


def title(target):
    return "Цель выполнена" if target % PRIME or not target else "Прайм взят" if target == PRIME else f"{target // PRIME}-й прайм взят"


def align(shown, near):
    """Игра показала shown (после прайма счёт с нуля), а должно быть около near -> полное число или None, если не сходится."""
    t = shown + PRIME * max(0, round((near - shown) / PRIME))
    return t if abs(t - near) <= 40 else None


# ---------------- фразы ----------------
ORDER = (("перв", 1), ("втор", 2), ("трет", 3), ("четверт", 4), ("пят", 5), ("шест", 6), ("седьм", 7), ("восьм", 8), ("девят", 9), ("десят", 10))
COUNT = {"два": 2, "три": 3, "четыре": 4, "пять": 5, "шесть": 6, "семь": 7, "восемь": 8, "девять": 9, "десять": 10}


ENDLESS = (r"\bбез\s+(всяк\w*\s+|каких\S*\s+)*(лимит|остановк|ограничен|перерыв|конца|предел|числа|цифр)|бесконечн|безлимит|нон.?стоп|non.?stop|\bне\s+останавлива|\bнескончаем|"
           r"\bпока\s+(я\s+)?(сам\s+)?не\s+(скаж|останов|выключ|напиш|верн|прид|надоест)|\bскольк\w*\s+(сможе|получит|влез|угодно|успе)|\bвечно\b")


def wanted(text):
    """Сколько кубков просят: ("cups", до скольки), ("more", сколько ещё) или ("endless", True) - без остановки. Числа нет или их несколько разных - None."""
    t = text.lower().replace("ё", "е")
    t = re.sub(r"\bпол(?:тор[ыа]|утора)\s+тысяч\w*", "1500", t)
    t = re.sub(r"\b(\d{1,3})[ .,](\d{3})\b", r"\1\2", t)                                  # «1 500», «1.500»
    t = re.sub(r"\b(\d+(?:[.,]\d+)?)\s*(?:к|k|тыс\w*|косар\w*)\b", lambda m: str(round(float(m.group(1).replace(",", ".")) * 1000)), t)      # «1.5к», «2 тысячи»
    t = re.sub(r"\b(два|три|четыре|пять|шесть|семь|восемь|девять|десять)\s+тыс\w*", lambda m: str(COUNT[m.group(1)] * 1000), t)
    if re.search(r"\bне\s+(останавлива|тормоз)\w*\s+(на|после|в)\b", t):              # «не останавливайся на 1000»
        return "endless", True
    found = set()
    for w, n in ORDER:
        if re.search(rf"\b{w}\w*\s+прайм", t):
            found.add(("cups", n * PRIME))
    for m in re.finditer(r"\b(\d{1,2}|два|три|четыре|пять|шесть|семь|восемь|девять|десять)\s*-?\s*(?:й|го|ый|ого)?\s+прайм", t):
        found.add(("cups", (int(m.group(1)) if m.group(1).isdigit() else COUNT[m.group(1)]) * PRIME))
    for m in re.finditer(r"(?<![\d.,])(\d{1,6})(?![\d.,]*\d)(\s*-?\s*\w*)", t):
        n, after, before = int(m.group(1)), m.group(2).strip(" -"), t[:m.start()]
        cups = re.match(r"куб|троф", after)
        if re.match(r"сил|уров|ур\b|лвл|монет|гем|мин|час|матч|боев|бо[йя]|прайм|го\b|й\b|раз", after) or n < 12 and not cups or re.search(r"(сил\w*|уровн\w*|лвл)\s+(до|на)?\s*$", before):
            continue
        more = re.search(r"(\bеще|\+|\bплюс)\s*(на|хотя бы|где-то|примерно)?\s*$", before) or re.match(r"\s*-?\s*\w*\s*(сверху|сверх|еще)\b", t[m.end(1):])
        found.add(("more" if more else "cups", n))
    if not found and re.search(ENDLESS, t):
        return "endless", True
    return found.pop() if len(found) == 1 and all(n > 0 for _, n in found) else None


def parse(text, brawlers, classes):
    """Фраза -> {"cmd": ...}. brawlers: {id: имя} - кого бот умеет, classes: {id: класс}. None - это не про цели."""
    t = text.lower().replace("ё", "е").strip()
    t = re.sub(r"\bне\s+(\S+(?:ешь|ишь|ете|ите))\s+ли\b", r"\1", t)        # «не запушишь ли» - это просьба, а не отказ
    short = len(t.split()) <= 5
    if short and re.fullmatch(r"(да|ага|угу|ок|окей|давай|начинай|поехали|го|погнали|вперед|yes)([ ,!.]+(да|давай|начинай|поехали|го|погнали|вперед))*[!. ]*", t):
        return {"cmd": "yes"}
    if short and re.fullmatch(r"(нет|не надо|не нужно|no)[!. ]*", t):
        return {"cmd": "no"}
    if short and re.search(r"\bпауз|приостанов", t):
        return {"cmd": "pause"}
    if short and re.search(r"продолж", t):
        return {"cmd": "resume"}
    if re.fullmatch(r"(стоп|хватит|прекрати|останови(сь|те)?)(\s+(играть|цель|пуш\S*|бота|это))?[!. ]*", t) or re.search(r"(отмени|убери|сбрось|забудь)\S*\s+(эту\s+)?цел", t):
        return {"cmd": "cancel"}
    if (short and re.search(r"\bстатус|\bцель\b|прогресс", t)) or re.search(r"сколько.{0,25}(остал|до прайм|кубк)", t):
        return {"cmd": "status"}
    if not re.search(PUSH, t) or re.search(ASK, t) or re.search(r"\bне\s+(надо\s+|нужно\s+)?(пуш|апа|апн|запуш)", t):
        return None
    w = wanted(t)
    target = w[1] if w and w[0] == "cups" else PRIME
    who = [b for b in brawlers if re.search(ALIASES.get(b, r"\b" + re.escape(brawlers[b].lower().replace("ё", "е")) + r"\b"), t)]
    if not who:
        for c, rx in CLASS_WORDS.items():
            if re.search(rx, t):
                who = [b for b in brawlers if classes.get(b) == c]
                return {"cmd": "goal", "brawlers": who, "target": target, "class": c, "upgrade": bool(re.search(r"прокач", t))}
    return {"cmd": "goal", "brawlers": who, "target": target, "class": None, "upgrade": bool(re.search(r"прокач", t))}


# ---------------- кубки ----------------
def results_since(brawler, t0, path=None):
    out = []
    try:
        with open(path or RESULTS, encoding="utf-8") as f:
            for line in f.read().splitlines()[-5000:]:
                try:
                    r = json.loads(line)
                    ts = time.mktime(time.strptime(r["t"], "%Y-%m-%d %H:%M:%S"))
                except Exception:
                    continue
                if r.get("brawler") == brawler and ts >= t0:
                    out.append(dict(r, ts=ts))
    except OSError:
        pass
    return out


def estimate(goal, rows=None, lobby=None):
    """Кубки сейчас: последнее число из лобби + изменения за матчи после него. Числа, которые не сходятся
    с расчётом больше чем на 40, - ошибка чтения, их не берём. -> int или None (точки отсчёта ещё нет)."""
    base = goal.get("base")
    if not base:
        return None
    rows = results_since(goal["brawler"], base["t"]) if rows is None else [r for r in rows if r["ts"] >= base["t"]]
    lobby = jload(LOBBY, {}) if lobby is None else lobby
    ev = [(r["ts"], 0, r) for r in rows]
    if lobby.get("t", 0) > base["t"] and isinstance(lobby.get("cups"), int):
        ev.append((lobby["t"], 1, lobby))
    c, odd = base["cups"], None
    for _, is_lobby, r in sorted(ev, key=lambda e: e[:2]):
        if is_lobby:
            near = align(r["cups"], c)
            c = c if near is None else near
            continue
        step = max(c // PRIME * PRIME, c + (r.get("delta") or 0))      # ниже взятого прайма кубки не падают
        tr = r.get("trophies")
        if isinstance(tr, int):                          # прайм взят - игра считает заново: «296» - это 1296, «40» после второго - 2040
            near = align(tr, step)
            if near is not None and near // PRIME > step // PRIME and step % PRIME < PRIME - 2:
                near = None                              # до новой тысячи ещё не дошли, это ошибка чтения
            want = str(step % PRIME)
            if near is not None and len(str(tr)) < len(want) and (want.startswith(str(tr)) or want.endswith(str(tr))) and abs(near - step) > 3:
                near = None                              # потерялась цифра: «46» прочиталось как «4»
            if near is not None:
                c, odd = near, None
                continue
            tr += PRIME * max(0, round((step - tr) / PRIME))
        c = step
        if odd is not None:
            odd += r.get("delta") or 0
        if isinstance(tr, int) and 40 < abs(tr - step) <= 200:        # не сходится: один раз - ошибка, два раза подряд одинаково - врёт точка отсчёта
            if odd is not None and abs(tr - odd) <= 3:
                c, odd = tr, None
            else:
                odd = tr
    return max(0, c)


def reached(g):
    """Когда цель была достигнута: (время, строки матчей до этого момента) или None. Нужна, если играли мимо цели."""
    base = g.get("base")
    if not base or g.get("first") is None or g.get("endless"):
        return None
    rows = results_since(g["brawler"], base["t"])
    c = estimate(g)
    if c is None or c < g["target"] and not any((estimate(g, rows[:i + 1], {}) or 0) >= g["target"] for i in range(len(rows))):
        return None
    for i, r in enumerate(rows):
        if estimate(g, rows[:i + 1], {}) >= g["target"]:
            return r["ts"], [q for q in results_since(g["brawler"], g.get("started") or base["t"]) if q["ts"] <= r["ts"]]
    return time.time(), results_since(g["brawler"], g.get("started") or base["t"])


def hold(margin=0):
    """Бот спрашивает перед новым боем: цель достигнута или просили остановиться? Тогда в бой не идём."""
    g = load()["active"]
    if not g:
        return None
    if g["status"] in RUN and asked():
        return "остановка по просьбе"
    if g["status"] in ("stopping", "finish"):
        return "остановка по просьбе" if g["status"] == "stopping" else "цель достигнута"
    # цель на паузе, а бота включили просто так, на том же бойце: до цели всё равно играем не дольше
    if g["status"] == "push" or g["status"] == "paused" and jload(P("config.json"), {}).get("brawler") == g["brawler"]:
        c = estimate(g)
        if not g.get("endless") and c is not None and c + margin >= g["target"]:
            return f"цель достигнута: {c} из {g['target']}"
    return None


def summary(g, rows=None):
    rows = results_since(g["brawler"], g.get("started") or time.time()) if rows is None else rows
    n = len(rows)
    good = sum(r["place"] <= (2 if r.get("kind") == "duo" else 4) for r in rows)
    return {"matches": n, "wins": sum(r["place"] == 1 for r in rows), "good": good, "cups": estimate(g),
            "minutes": round((time.time() - g["started"]) / 60) if g.get("started") else 0}


def describe(d, names):
    g = d["active"]
    if not g:
        return "Сейчас цели нет. Напиши, например: «запушь Гаса до 1500»."
    nm, s = names.get(g["brawler"], g["brawler"]), summary(g)
    st = {"proposed": "жду твоего «да»", "start": "готовлю игру", "select": "выбираю бойца", "push": "играю", "finish": "проверяю кубки",
          "paused": "на паузе", "stopping": "доигрываю матч и остановлюсь"}.get(g["status"], g["status"])
    text = f"Цель: {nm}, {aim(g)}. Сейчас: {st}."
    if g.get("endless") and s["cups"] is not None:
        text += f" Кубков {s['cups']}."
    if s["cups"] is not None and g["target"]:
        text += f" Кубков {s['cups']}, осталось {max(0, g['target'] - s['cups'])}."
    if s["matches"]:
        text += f" Матчей {s['matches']}, побед {s['wins']}."
    if g.get("why"):
        text += f" Причина: {str(g['why']).rstrip('.')}."
    if d["queue"]:
        text += " Дальше в очереди: " + ", ".join(f"{names.get(q['brawler'], q['brawler'])} ({aim(q)})" for q in d["queue"]) + "."
    return text
