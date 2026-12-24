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
PRIME = 1000                              # прайм - столько кубков на бойце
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


def new_goal(brawler, target=PRIME):
    return {"brawler": brawler, "target": int(target), "kind": "showdown", "status": "proposed", "created": time.time()}


# ---------------- фразы ----------------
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
    m = re.search(r"\bдо\s*(\d{2,4})\b|\b(\d{3,4})\s*куб", t)
    target = int(next((g for g in m.groups() if g), 0)) if m else PRIME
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
            for line in f.read().splitlines()[-600:]:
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
            c = r["cups"] if abs(r["cups"] - c) <= 40 else c
            continue
        step = c + (r.get("delta") or 0)
        tr = r.get("trophies")
        if isinstance(tr, int) and step >= PRIME - 2 and abs(tr + PRIME - step) <= 40:
            c, odd = tr + PRIME, None                    # прайм взят, игра считает заново: «296» - это 1296
            continue
        c = tr if isinstance(tr, int) and abs(tr - step) <= 40 else step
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
    if not base or g.get("first") is None:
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
        if c is not None and c + margin >= g["target"]:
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
        return "Сейчас цели нет. Напиши, например: «запушь прайм на Гасе»."
    nm, s = names.get(g["brawler"], g["brawler"]), summary(g)
    st = {"proposed": "жду твоего «да»", "start": "готовлю игру", "select": "выбираю бойца", "push": "играю", "finish": "проверяю кубки",
          "paused": "на паузе", "stopping": "доигрываю матч и остановлюсь"}.get(g["status"], g["status"])
    text = f"Цель: {nm}, {g['target']} кубков. Сейчас: {st}."
    if s["cups"] is not None:
        text += f" Кубков {s['cups']}, осталось {max(0, g['target'] - s['cups'])}."
    if s["matches"]:
        text += f" Матчей {s['matches']}, побед {s['wins']}."
    if g.get("why"):
        text += f" Причина: {str(g['why']).rstrip('.')}."
    if d["queue"]:
        text += " Дальше в очереди: " + ", ".join(names.get(q["brawler"], q["brawler"]) for q in d["queue"]) + "."
    return text
