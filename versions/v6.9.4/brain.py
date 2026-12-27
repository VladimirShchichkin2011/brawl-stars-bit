"""Мозг бота v6: учится на своих матчах, какую тактику выбирать в какой ситуации.

Это обучение с подкреплением (контекстный бандит с томпсоновской выборкой):
  * раз в DECIDE секунд бот смотрит на ситуацию (здоровье, враги, газ, ящики...) и выбирает тактику;
  * всё пишется в experience.jsonl: ситуация -> тактика -> что стало со здоровьем -> какое место;
  * после матча «python brain.py train <боец>» считает для каждой тактики, НАСКОЛЬКО она лучше обычной
    в такой ситуации и насколько мы в этом уверены (байесовская регрессия);
  * в начале матча бот «бросает кубик» с учётом неуверенности: неизвестное иногда пробует, плохое перестаёт,
    хорошее берёт всё чаще. Большой нейросети тут нужны тысячи матчей, а этому способу хватает десятков;
  * командир (LLM) - учитель: в бою подсказывает тактику (часть подсказок бот пробует), после матча
    разбирает ошибки: «вот тут надо было иначе» - это тоже уходит в обучение, но с малым весом:
    последнее слово за результатами матчей;
  * каждый CONTROL_EVERY-й матч играется БЕЗ мозга. Так видно, стал ли бот от обучения играть лучше.
    Если с мозгом заметно хуже - осторожность повышается вдвое (автооткат).

Файлы: experience.jsonl (опыт), lessons.jsonl (разборы командира), brain_<боец>.json (чему научился),
brain_report.json (для вкладки «Обучение»).
"""
import json
import math
import os
import random
import sys
import time

import numpy as np

ROOT = os.environ.get("BS_ROOT") or os.path.dirname(os.path.abspath(__file__))
EXP_PATH = os.path.join(ROOT, "experience.jsonl")
LESSONS_PATH = os.path.join(ROOT, "lessons.jsonl")
RESULTS_PATH = os.path.join(ROOT, "results.jsonl")
STATE_PATH = os.path.join(ROOT, "brain_state.json")
REPORT_PATH = os.path.join(ROOT, "brain_report.json")

ACTIONS = ["auto", "aggressive", "defensive", "farm", "hide"]
NAMES = {"auto": "обычный", "aggressive": "давить", "defensive": "осторожно", "farm": "ящики", "hide": "спрятаться в кустах"}
DECIDE = 3.0                # раз в столько секунд оцениваем положение
HOLD = 8.0                  # тактику держим не меньше (если здоровье резко не упало)
GAMMA = 0.8                 # решение отвечает в основном за ближайшие ~15 с, а не за весь матч
MIN_EPISODES = 8            # меньше матчей - мозг ещё не решает, только записывает
CONTROL_EVERY = 4
MAX_HIDE = 8                # не больше стольких решений «прятаться» подряд (иначе выкинет за неактивность)

FEATS = ["hp", "enemy", "enemy_d", "enemy_hp", "enemies", "gas", "box", "box_d", "ally", "time", "hurt", "hp_adv", "bush"]


def features(d):
    """Ситуация -> числа около 0..1. d - словарь, чего не знаем - None."""
    hp = 1.0 if d.get("hp") is None else d["hp"]
    e, ed = d.get("enemy_d") is not None, d.get("enemy_d")
    eh = 0.7 if d.get("enemy_hp") is None else d["enemy_hp"]
    g = d.get("gas")
    b = d.get("box_d")
    return [round(float(v), 3) for v in (
        hp, 1.0 if e else 0.0, min(ed, 0.6) / 0.6 if e else 1.0, eh if e else 0.7, min(d.get("enemies", 0), 4) / 4,
        max(0.0, 1 - g / 0.3) if g is not None else 0.0, 0.0 if b is None else 1.0,
        1.0 if b is None else min(b, 0.6) / 0.6, 1.0 if d.get("ally") else 0.0, min(d.get("time", 0), 150) / 150,
        min(1.0, max(0.0, d.get("hurt", 0.0))), (hp - eh) if e else 0.0, 1.0 if d.get("bush") else 0.0)]


PHI = ["всегда", "здоровье", "мало здоровья", "враг рядом", "враг далеко", "мало здоровья и враг рядом",
       "мало здоровья и враг далеко", "враг слабее нас", "врагов несколько", "газ близко", "есть ящик",
       "ящик в начале матча", "конец матча", "нас бьют", "союзник", "никого не видно и мало здоровья"]


def phi(f):
    """Признаки, на которых учимся: простые условия и их сочетания."""
    hp, en, ed, eh, n, gas, box, bd, ally, t, hurt, adv, bush = f
    low, near = float(hp < 0.45), en * float(ed < 0.35)
    far = en * (1 - near / en if en else 0.0)
    return np.array([1.0, hp - 0.7, low, near, far, low * near, low * far, float(en and adv > 0.15), float(n > 0.3),
                     gas, box, box * float(t < 0.2), float(t > 0.6), min(1.0, hurt * 3), ally, low * (1 - en)])


# ---------------- файлы ----------------
def jload(p, default):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def jsave(p, data):
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, p)


def jlines(p):
    out = []
    try:
        with open(p, encoding="utf-8") as f:
            for l in f:
                try:
                    out.append(json.loads(l))
                except ValueError:
                    pass                  # недописанная строка (бота выключили) - пропускаем
    except OSError:
        pass
    return out


def append(p, rec):
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def model_path(brawler):
    return os.path.join(ROOT, f"brain_{brawler}.json")


def with_places(episodes, results):
    """К каждому матчу приписываем место из results.jsonl (ближайшая запись рядом с концом матча)."""
    ts = []
    for r in results:
        try:
            ts.append((time.mktime(time.strptime(r["t"], "%Y-%m-%d %H:%M:%S")), r))
        except (KeyError, ValueError):
            pass
    used, out = set(), []
    for e in episodes:
        best = None
        for i, (t, r) in enumerate(ts):
            if i not in used and e["start"] + 8 < t < e["end"] + 60 and (best is None or abs(t - e["end"]) < abs(ts[best][0] - e["end"])):
                best = i
        if best is not None:
            used.add(best)
            r = ts[best][1]
            # в паре 5 команд: переводим в шкалу 1-10, чтобы сравнивать с одиночным (1,2,3,4,5 -> 1,3,5,7,9)
            eff = r["place"] * 2 - 1 if r.get("kind") == "duo" else r["place"]
            out.append(dict(e, place=min(10, eff), raw=r["place"], kind=r.get("kind", "solo"), delta=r.get("delta")))
    return out


# ---------------- игра: выбор тактики ----------------
class Brain:
    """Живёт внутри бота. begin() - начало матча, act() - выбрать тактику, end() - записать матч."""
    def __init__(self, brawler, base, explore=0.25, control_every=CONTROL_EVERY, log=print):
        self.brawler, self.base, self.explore, self.control_every, self.log = brawler, base, explore, control_every, log
        self.nets, self.margin, self.ep = {}, 0.02, None
        self.mtime = 0
        self.why = ""

    def load(self):
        p = model_path(self.brawler)
        try:
            m = os.path.getmtime(p)
            if m != self.mtime:
                d = jload(p, None)
                if d and d.get("phi") == PHI and d.get("base") == self.base:
                    self.nets = {a: (np.array(x["mean"]), np.array(x["chol"])) for a, x in d["adv"].items()}
                    self.margin, self.mtime = d["margin"], m
                    self.log(f"МОЗГ: загрузил опыт {d['episodes']} матчей")
                else:
                    self.nets = {}
        except OSError:
            self.nets = {}

    def begin(self, now):
        self.load()
        st = jload(STATE_PATH, {})
        n = st.get("matches", 0) + 1
        st["matches"] = n
        try:
            jsave(STATE_PATH, st)
        except OSError:
            pass
        control = self.control_every > 0 and n % self.control_every == 0
        self.ep = {"id": int(now), "start": now, "end": now, "brawler": self.brawler, "base": self.base,
                   "arm": "control" if control else "learn", "trained": bool(self.nets), "steps": []}
        self.hides = 0
        # «кубик» бросаем один раз на матч, а не каждые 3 с: в похожей ситуации решение то же самое,
        # и бот не мечется между тактиками. Неизвестное по-прежнему пробуем - но целый матч подряд
        self.dice = {a: m + L @ np.random.standard_normal(L.shape[1]) for a, (m, L) in self.nets.items()}
        self.held = None                                 # (тактика, источник, до какого времени, здоровье тогда)
        self.log("МОЗГ: " + ("контрольный матч - играю без мозга, для сравнения" if control else
                             "играю и учусь" + ("" if self.nets else " (пока собираю опыт)")))

    def values(self, f):
        """{тактика: (насколько лучше обычной, неуверенность)}"""
        x = phi(f)
        return {a: (float(x @ m), float(np.linalg.norm(x @ L))) for a, (m, L) in self.nets.items()}

    def act(self, situation, now, advice=None):
        """advice - свежая подсказка командира (имя тактики) или None. -> имя тактики"""
        f = features(situation)
        a, src = self.base, "base"
        ok = [x for x in ACTIONS if x != "hide" or (self.hides < MAX_HIDE and situation.get("bushes"))]
        hp = f[0]
        if self.held and self.held[0] in ok and now < self.held[2] and hp > self.held[3] - 0.25:
            a, src = self.held[0], self.held[1]          # только что решили - доводим до конца
        elif self.ep and self.ep["arm"] == "learn":
            if advice in ok and random.random() < 0.20:
                a, src = advice, "teacher"               # пробуем совет учителя
            elif self.nets:
                best = 0.0
                for x, (q, u) in self.values(f).items():
                    if x in ok and x != self.base:
                        v = float(phi(f) @ self.dice[x]) - self.margin
                        if self.held and x == self.held[0]:
                            v += 0.03                    # при равных - остаёмся на прежней
                        if v > best:
                            a, src, best = x, ("brain" if q - self.margin > 0 else "explore"), v
            elif random.random() < self.explore:
                a, src = random.choice(ok), "explore"      # опыта ещё нет - пробуем разное
            self.held = (a, src, now + HOLD, hp)
        if a == "hide" and a not in ok:
            a, src = self.base, "base"
        self.hides = self.hides + 1 if a == "hide" else 0
        if self.ep:
            self.ep["steps"].append({"t": round(now - self.ep["start"], 1), "f": f, "a": a, "s": src})
        self.why = src
        return a

    def end(self, now, extra=None):
        ep, self.ep = self.ep, None
        if ep and len(ep["steps"]) >= 3:
            ep["end"] = now
            ep.update(extra or {})
            append(EXP_PATH, ep)
            return ep
        return None


# ---------------- обучение ----------------
def returns(ep):
    """Награда каждого шага: своё здоровье, здоровье врага, сломанные ящики, газ, а в конце - место.
    Складываем с угасанием от конца к началу."""
    S = ep["steps"]
    G = (5.5 - ep["place"]) / 4.5
    out = [0.0] * len(S)
    for i in range(len(S) - 1, -1, -1):
        if i + 1 < len(S):
            a, b = S[i]["f"], S[i + 1]["f"]
            dh = b[0] - a[0]
            r = dh if dh < 0 else 0.4 * dh
            if a[1] and b[1]:                                  # враг был и остался: сколько у него сняли
                r += 0.5 * max(-0.3, min(1.0, a[3] - b[3]))
            elif a[1] and not b[1] and a[3] < 0.4 and a[2] < 0.4:   # раненый враг рядом пропал - добили
                r += 0.4
            if a[6] and a[7] < 0.35 and not b[6]:               # ящик рядом пропал - сломали
                r += 0.25
            r -= 0.15 if b[5] > 0.7 else 0.0
            G = r + GAMMA * G
        out[i] = G
    return out


def dataset(eps, lessons):
    """-> признаки, тактики, награды, веса, номер матча"""
    X, A, Y, w, E = [], [], [], [], []
    by_id = {}
    for l in lessons:
        by_id.setdefault(l.get("id"), []).extend(l.get("moments") or [])
    for age, e in enumerate(reversed(eps)):
        G = returns(e)
        k = 0.997 ** age                          # старые матчи весят меньше
        for s, g in zip(e["steps"], G):
            if s["a"] in ACTIONS and len(s["f"]) == len(FEATS):
                X.append(phi(s["f"])); A.append(s["a"]); Y.append(g); w.append(k); E.append(age)
        for m in by_id.get(e["id"], []):          # уроки учителя: в этот момент лучше было другое
            i = m.get("i")
            if isinstance(i, int) and 0 <= i < len(e["steps"]) and m.get("better") in ACTIONS \
                    and m["better"] != e["steps"][i]["a"] and len(e["steps"][i]["f"]) == len(FEATS):
                X.append(phi(e["steps"][i]["f"])); A.append(m["better"]); Y.append(G[i] + 0.15); w.append(0.3 * k); E.append(age)
    return np.array(X, float), np.array(A), np.array(Y, float), np.array(w, float), np.array(E, int)


def fit(X, A, Y, w, base, prior=0.12):
    """Сначала - чего вообще ждать от ситуации (по обычной тактике), потом - поправка каждой тактики к этому."""
    B = X[A == base] if (A == base).sum() >= 50 else X
    yb, wb = (Y[A == base], w[A == base]) if (A == base).sum() >= 50 else (Y, w)
    v = np.linalg.solve(B.T @ (B * wb[:, None]) + 1.0 * np.eye(X.shape[1]), B.T @ (yb * wb))
    res = Y - X @ v
    s2 = float(np.average((yb - B @ v) ** 2, weights=wb)) + 1e-3
    adv = {}
    for a in ACTIONS:
        if a == base:
            continue
        k = A == a
        x, r, q = X[k], res[k], w[k]
        P = np.eye(X.shape[1]) / prior ** 2 + (x.T @ (x * q[:, None])) / s2
        C = np.linalg.inv(P)
        adv[a] = (C @ (x.T @ (r * q)) / s2, np.linalg.cholesky((C + C.T) / 2 + 1e-9 * np.eye(len(C))))
    return adv


SITUATIONS = [
    ("Мало здоровья, враг вплотную", {"hp": .25, "enemy_d": .08, "enemy_hp": .7, "enemies": 1, "time": 60}),
    ("Мало здоровья, враг далеко", {"hp": .25, "enemy_d": .35, "enemy_hp": .8, "enemies": 1, "time": 60}),
    ("Полное здоровье, враг слабее", {"hp": .95, "enemy_d": .2, "enemy_hp": .3, "enemies": 1, "time": 60}),
    ("Полное здоровье, двое врагов", {"hp": .95, "enemy_d": .2, "enemy_hp": .9, "enemies": 2, "time": 60}),
    ("Начало матча, рядом ящик", {"hp": 1., "box_d": .2, "time": 5}),
    ("Никого не видно, газ близко", {"hp": .9, "gas": .1, "time": 90}),
    ("Никого не видно, конец матча", {"hp": .9, "time": 130}),
]


def compare(eps, cut=0.0):
    """Среднее место с мозгом и без (только матчи, где мозг уже решал)."""
    rows = [e for e in eps if e["start"] >= cut and (e["arm"] == "control" or e.get("trained"))]
    L, C = [e["place"] for e in rows if e["arm"] == "learn"], [e["place"] for e in rows if e["arm"] == "control"]
    return L, C


def train(brawler, log=print):
    eps = with_places([e for e in jlines(EXP_PATH) if e.get("brawler") == brawler], jlines(RESULTS_PATH))[-400:]
    lessons = jlines(LESSONS_PATH)
    st = jload(STATE_PATH, {})
    br = st.setdefault("by", {}).setdefault(brawler, {"margin": 0.02, "cut": 0.0, "rollbacks": 0})
    L, C = compare(eps, br["cut"])
    note = ""
    if len(L) >= 15 and len(C) >= 5:
        se = math.sqrt(np.var(L) / len(L) + np.var(C) / len(C))
        if np.mean(L) - np.mean(C) > max(0.8, se):
            br["margin"], br["cut"], br["rollbacks"] = min(0.6, br["margin"] * 2 + 0.03), eps[-1]["start"] + 1, br["rollbacks"] + 1
            note = f"с мозгом хуже ({np.mean(L):.1f} против {np.mean(C):.1f}) - делаю мозг осторожнее"
            log("ОБУЧЕНИЕ: " + note)
    rep = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "brawler": brawler, "episodes": len(eps), "note": note,
           "steps": sum(len(e["steps"]) for e in eps), "need": MIN_EPISODES, "ready": False, "table": [],
           "lessons": sum(len(l.get("moments") or []) for l in lessons), "rollbacks": br["rollbacks"]}
    Lall, Call = compare(eps)
    rep["learn"], rep["control"] = [len(Lall), round(float(np.mean(Lall)), 2) if Lall else None], [len(Call), round(float(np.mean(Call)), 2) if Call else None]
    rep["last"] = [{"t": time.strftime("%H:%M", time.localtime(e["end"])), "arm": e["arm"], "trained": bool(e.get("trained")),
                    "place": e["raw"], "kind": e["kind"], "delta": e["delta"], "steps": len(e["steps"]),
                    "tried": sorted({NAMES[s["a"]] for s in e["steps"] if s["s"] != "base" and s["a"] in NAMES})} for e in eps[-15:]][::-1]
    rep["curve"] = [{"i": i, "arm": e["arm"], "trained": bool(e.get("trained")), "place": e["place"]} for i, e in enumerate(eps[-120:])]
    if len(eps) >= MIN_EPISODES:
        base = jload(os.path.join(ROOT, "config.json"), {}).get("mode") or eps[-1]["base"]
        base = base if base in ACTIONS else "auto"
        X, A, Y, w, _ = dataset(eps, lessons)
        adv = fit(X, A, Y, w, base)
        jsave(model_path(brawler), {"phi": PHI, "base": base, "margin": br["margin"], "episodes": len(eps),
                                    "adv": {a: {"mean": np.round(m, 5).tolist(), "chol": np.round(L, 5).tolist()}
                                            for a, (m, L) in adv.items()}})
        b = Brain(brawler, base, log=lambda *_: None)
        b.nets = adv
        for name, sit in SITUATIONS:
            v = b.values(features(sit))
            a = max(v, key=lambda x: v[x][0] - v[x][1])
            q, u = v[a]
            sure = q - u > br["margin"]
            rep["table"].append({"name": name, "action": NAMES[a if sure else base], "learned": bool(sure),
                                 "sure": round(min(0.99, 0.5 + 0.5 * math.erf((q - br["margin"]) / max(u, 1e-6) / math.sqrt(2))), 2)})
        rep["ready"], rep["base"] = True, NAMES[base]
        cnt = {a: 0 for a in ACTIONS}
        for a in A:
            cnt[a] += 1
        rep["tried"] = {NAMES[a]: c for a, c in cnt.items()}
    jsave(STATE_PATH, dict(jload(STATE_PATH, {}), by=st["by"]))
    jsave(REPORT_PATH, rep)
    log(f"ОБУЧЕНИЕ: {len(eps)} матчей, {rep['steps']} решений, уроков командира {rep['lessons']}" +
        ("" if rep["ready"] else f" - нужно ещё {MIN_EPISODES - len(eps)} матчей, чтобы начать решать самому"))
    return rep


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "train":
        train(sys.argv[2])
    else:
        print("python brain.py train <боец>")
