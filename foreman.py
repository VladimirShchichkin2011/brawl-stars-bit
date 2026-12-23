"""Исполнитель целей командира (v6.7). Запускает его приложение, когда в чате поставлена цель.

Порядок: дождаться конца боя -> остановить бота -> лобби -> выбрать бойца -> прочитать кубки -> запустить бота
-> следить -> на цели остановить -> проверить кубки в лобби -> отчёт в чат -> следующая цель из очереди.
Нажимает только в меню и только то, что узнал (ADB). Ничего не покупает и не улучшает. Не понял экран -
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

import goals
import hands
from goals import P
from menus import NEXT_POS, SCREENS, MenuNavigator, lobby_cups

API = "http://127.0.0.1:8765"
BATTLE_WAIT = 300                          # дольше бой не идёт
QUIET = 900                                # столько секунд без нового матча - что-то не так
NO_PROGRESS = 30                           # матчей без роста кубков
BRAWLERS_BTN = (92, 497)                   # «БОЙЦЫ» в лобби слева
# имена на карточках: нужны все, чтобы не спутать похожие (ГАС и ГРЕЙ, ДЖЕКИ и ДЖЕССИ)
CARD = {"gus": "гас", "el_primo": "эль примо", "shelly": "шелли", "edgar": "эдгар", "jacky": "джеки"}
OTHERS = ["нита", "кольт", "булл", "брок", "барли", "поко", "роза", "джесси", "динамайк", "тик", "8-бит", "рико", "дэррил", "пенни",
          "карл", "бо", "эмз", "сту", "пайпер", "пэм", "фрэнк", "биби", "беа", "нани", "гриф", "гром", "бонни", "гэйл", "колетт",
          "белль", "эш", "лола", "сэм", "мэнди", "мэйси", "хэнк", "перл", "ларри и лори", "анджело", "берри", "шейд", "мипл", "транк",
          "мортис", "тара", "джин", "макс", "мистер п", "спраут", "байрон", "скуик", "лу", "гавс", "базз", "фэнг", "ева", "джанет",
          "отис", "бастер", "грей", "виллоу", "даг", "чак", "чарли", "мико", "мелоди", "лили", "клэнси", "мо", "джуджу", "олли",
          "луми", "финкс", "алли", "мина", "зигги", "спайк", "ворон", "леон", "сэнди", "амбер", "мэг", "вольт", "честер",
          "корделиус", "кит", "драко", "кэндзи"]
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


def which_card(text):
    """Имя с карточки -> (id или русское имя, доля ошибок). Короткие имена должны совпасть полностью."""
    s = hands.skel(text)
    best, bd = None, 9.0
    for key, name in list(CARD.items()) + [(o, o) for o in OTHERS]:
        w = hands.skel(name)
        if abs(len(w) - len(s)) > (0 if len(w) <= 4 else 2):
            continue
        d = max(hands._dist(w, s), hands._dist(s, w))
        if d < bd:
            best, bd = key, d
    return (best, bd) if bd <= (0.0 if len(s) <= 3 else 0.26 if len(s) <= 4 else 0.34) else (None, bd)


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
        say(f"нажал «{what}» ({x}, {y})")
        self.nav.dev.click(int(x), int(y))
        self.nav.last_tap = time.time()

    def go_lobby(self, limit=150):
        """Дойти до лобби с любого экрана меню. В бою ждём его конца."""
        t0, backs, unknown = time.time(), 0, 0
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
            else:
                unknown += 1
                if unknown >= 8 and backs < 4:          # дали экрану загрузиться - теперь «Назад»
                    say("незнакомый экран - нажал «Назад»")
                    self.nav.dev.keyevent(4)
                    backs, unknown = backs + 1, 5
            self.sleep(2.0)
        raise Stuck("не смог выйти в лобби")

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
        if any(near("столкновение", t) <= 0.34 for t in names):
            return None
        for t in names:
            for w in NOT_SHOWDOWN:
                if len(t) >= 5 and near(w, t) <= 0.3:
                    return w.upper()
        return None

    # ---------- выбор бойца ----------
    def cards(self, img):
        """Карточки бойцов на экране: {кто: (x, y)}. Два чтения: обычное и только белые буквы."""
        out = {}
        for pic in (img, white(img)):
            for t, x, y in self.nav.read(pic, (0, 60, 1920, 1080), 1.5):
                who, d = which_card(t)
                if who and (who not in out or d < out[who][2]):
                    out[who] = (x, y, d)
        return out

    def select(self, brawler):
        """Лобби -> БОЙЦЫ -> карточка -> ВЫБРАТЬ -> лобби."""
        name = CARD.get(brawler)
        if name is None:
            raise Stuck("не знаю, как этот боец подписан в игре")
        self.tap(*BRAWLERS_BTN, "БОЙЦЫ")
        self.sleep(2.5)
        seen, same = None, 0
        for page in range(32):
            self.check()
            hands.lock(60)
            img = self.shot()
            C = self.cards(img)
            if page == 0 and len(C) < 2:
                self.sleep(2.0)
                img = self.shot()
                C = self.cards(img)
                if len(C) < 2:
                    raise Stuck("не открылся список бойцов")
            if brawler in C and C[brawler][1] > 150:
                break
            key = sorted(C)
            same = same + 1 if key == seen else 0
            if same >= 2:
                raise Stuck(f"не нашёл в списке бойца {name.upper()}")
            seen = key
            self.nav.dev.swipe(960, 800, 960, 420, 0.7)
            self.sleep(1.6)
        else:
            raise Stuck(f"не нашёл в списке бойца {name.upper()}")
        x, y, _ = C[brawler]
        self.tap(x - 60, y - 70, name.upper())
        for _ in range(4):
            self.sleep(1.8)
            img = self.shot()
            T = self.words(img)
            right = any(which_card(t["text"])[0] == brawler for t in T)
            btn = next((t for t in T if is_choose(t["text"])), None)
            if btn and right:
                # на этом же экране есть «УЛУЧШИТЬ» с ценой - это нормально, лишь бы не вплотную к нашей кнопке
                bad = next((t["text"] for t in T if t is not btn and hands.is_forbidden(t["text"])
                            and abs(t["x"] - btn["x"]) < (t["w"] + btn["w"]) / 2 + 15 and abs(t["y"] - btn["y"]) < (t["h"] + btn["h"]) / 2 + 15), None)
                if bad:
                    raise Stuck(f"вплотную к «ВЫБРАТЬ» стоит «{bad}», нажимать не стал")
                self.tap(btn["x"], btn["y"], "ВЫБРАТЬ")
                self.sleep(2.0)
                return
        raise Stuck(f"открыл {name.upper()}, но не вижу кнопку «ВЫБРАТЬ»")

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
        if not g.get("selected"):
            self.put(status="select")
            self.select(g["brawler"])
            img = self.go_lobby(60)
            self.put(selected=True)
        c = self.cups_here(img)
        if c is None:
            raise Stuck("не смог прочитать кубки бойца в лобби")
        g = self.check()
        kw = {"base": {"t": time.time(), "cups": c}}
        if g.get("first") is None:
            kw |= {"first": c, "started": time.time(), "mark": {"n": 0, "best": c}, "old": self.old_settings()}
        self.put(**kw)
        if c >= g["target"]:
            return True
        self.put(f"{nm}: сейчас {c} кубков, до цели {g['target'] - c}. Начинаю играть.", status="push")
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
                    say(f"матч {s['matches']}: кубков {s['cups']} из {g['target']}")
                seen, quiet_t = s["matches"], time.time()
            if s["cups"] is not None and s["cups"] >= g["target"]:
                return True
            m = g.get("mark") or {"n": 0, "best": s["cups"]}
            if s["cups"] is not None and s["cups"] > m["best"]:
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
        got = "" if g.get("first") is None else f" Было {g['first']}, набрал {cups - g['first']:+d}."
        prime = "Прайм взят" if g["target"] == goals.PRIME else "Цель выполнена"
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
                c = self.cups_here(img)
                if c is not None and c < g["target"]:      # счёт разошёлся с игрой - верим игре и играем дальше
                    self.put(f"Проверил в лобби: на самом деле {c} кубков, осталось {g['target'] - c}. Продолжаю.", status="start")
                    continue
                text = self.report(self.goal(), c if c is not None else est)
                return self.close("done", text + ("" if c is not None else " Число в лобби не прочиталось, это по моему счёту."))

    def run(self):
        goals.clear_ask()
        while True:
            try:
                if not self.run_goal():
                    return
            except Halt:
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
                        goals.news(d, f"Остановился, цель снял. Кубков: {s['cups'] if s['cups'] is not None else 'не знаю'}, матчей сыграл {s['matches']}.")
                        goals.save(d)
                    else:
                        self.put("Пауза, бот выключен. Напиши «продолжи», когда можно.", status="paused", why="ты попросил", selected=False)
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
                manual = " Можешь сам выбрать этого бойца в игре и написать «продолжи, боец выбран»." if g["status"] == "select" else ""
                self.put(f"Остановился: {why}.".replace("..", ".") + manual + f" Снимок и журнал лежат в requests/{rid}.", status="paused", why=why)
                return
            finally:
                hands.unlock()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    Foreman().run()
