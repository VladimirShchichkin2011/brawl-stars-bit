"""Командир v6 - учитель бота. Работает рядом с ботом, модель - на твоём сервере (OpenWebUI).

  * ВИДИТ игру: если модель принимает картинки - получает снимок экрана; если нет - карту боя буквами
    (стены, кусты, газ, враги, ящики) и все надписи с экрана. Проверяется само при запуске;
  * В БОЮ раз в несколько секунд советует тактику и куда идти (advice.json). Бот пробует часть советов и по
    результатам матчей решает, каким верить;
  * РУКИ (hands.py): если бот застрял на незнакомом экране или ты попросил в чате - нажимает в игре сам;
  * ПОСЛЕ МАТЧА разбирает, где бот ошибся (lessons.jsonl), - это идёт в обучение (brain.py).

Настройки - commander.json, ключ - api_key.txt (никуда, кроме твоего сервера, не отправляется).
"""
import base64
import json
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.request

import cv2
import numpy as np

import brain
import hands
from menus import MenuNavigator

ROOT = os.environ.get("BS_ROOT") or os.path.dirname(os.path.abspath(__file__))
P = lambda n: os.path.join(ROOT, n)
CMD_CFG, KEY, CLOG, STATE = P("commander.json"), P("api_key.txt"), P("commander_log.jsonl"), P("commander_state.json")
TASK, ALIVE = P("hands_task.json"), P("commander_alive.json")
# model - умная: чат, разборы, руки. fast_model - быстрая: советы в бою (там ответ нужен за секунды)
DEFAULT = {"base_url": "", "model": "", "vision_model": "", "fast_model": "qwen38-4b-distilled", "battle_every_s": 4, "timeout_s": 150}
BATTLE_MAX_S = 7.0          # модель отвечает дольше - в бою не советует: совет опоздает
CHAT_BUSY = P("chat_busy.json")
TACTICS = {"auto": "balanced default", "aggressive": "chase enemies hard, stay close",
           "defensive": "keep distance, retreat early", "farm": "break power cube boxes, avoid fights",
           "hide": "sit in the nearest bush, fight only if someone comes very close"}


def say(text):
    print(time.strftime("%H:%M:%S ") + text, flush=True)


def log(entry):
    entry["t"] = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(CLOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def parse_json(text):
    """Первый целый {...} в ответе: модели любят думать вслух и оборачивать JSON в ```."""
    text = text.split("</think>")[-1]
    dec = json.JSONDecoder()
    for m in re.finditer(r"\{", text):
        try:
            d, _ = dec.raw_decode(text[m.start():])
            if isinstance(d, dict):
                return d
        except ValueError:
            continue
    raise ValueError(f"в ответе нет JSON: {text[:120]}")


def image_test(prompt):
    return prompt.startswith(("Connection test", "Two 3-digit"))


class LLM:
    def __init__(self):
        self.cfg = dict(DEFAULT, **brain.jload(CMD_CFG, {}))
        self.sees = False
        self.why_blind = ""
        self.quick = {}              # модель -> True: понимает просьбу «не думай вслух» и отвечает быстрее

    def key(self):
        with open(KEY, encoding="utf-8") as f:
            return f.read().strip()              # перечитываем: ключ могли сменить

    def _http(self, path, body=None, timeout=None):
        req = urllib.request.Request(self.cfg["base_url"].rstrip("/") + path,
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.key()}"})
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.cfg["timeout_s"]) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:      # сервер объясняет причину в теле ответа
            raise RuntimeError(f"HTTP {e.code}: {e.read().decode(errors='replace')[:200]}") from None

    def models(self):
        d = self._http("/api/models")
        return [m["id"] for m in (d.get("data", []) if isinstance(d, dict) else d) if isinstance(m, dict) and m.get("id")]

    def resolve(self, name):
        """Имя из интерфейса -> ID модели на сервере."""
        ids = self.models()
        if name in ids:
            return name
        words = re.split(r"[\s·:()]+", name.lower())
        return next((i for i in ids if all(w in i.lower() for w in words if w)), None)

    def ask(self, prompt, image=None, model=None, temperature=0.2, timeout=None, quick=None):
        content = prompt
        if image is not None:
            k = 960 / image.shape[1]
            _, buf = cv2.imencode(".jpg", cv2.resize(image, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 75])
            content = [{"type": "text", "text": prompt},
                       {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode()}}]
        model = model or (self.cfg["vision_model"] if image is not None and self.cfg["vision_model"] else self.cfg["model"])
        body = {"model": model, "messages": [{"role": "user", "content": content}], "temperature": temperature, "stream": False}
        if self.quick.get(model) if quick is None else quick:
            body["chat_template_kwargs"] = {"enable_thinking": False}
        while time.time() < brain.jload(CHAT_BUSY, {}).get("until", 0) and not image_test(prompt):
            time.sleep(0.5)                       # ты пишешь в чат - уступаем модель тебе
        d = self._http("/api/chat/completions", body, timeout)
        return parse_json(d["choices"][0]["message"]["content"])

    def speed(self, model, q):
        """Сколько секунд модель отвечает на такой вопрос (inf - не ответила). Заодно пробуем отключить «мысли вслух»."""
        best = float("inf")
        for quick in (False, True):
            t0 = time.time()
            try:
                self.ask(q, model=model, timeout=60 if best == float("inf") else min(60, best + 1), quick=quick)
                dt = time.time() - t0
                if quick:
                    self.quick[model] = dt < best * 0.75
                best = min(best, dt)
            except Exception:
                pass
            if best < 2.5:
                break
        return best

    def check_eyes(self, model=None, timeout=60):
        """Правда ли модель видит: показываем три случайных числа и просим прочитать."""
        nums = [random.randint(100, 999) for _ in range(2)]
        img = np.full((360, 640, 3), (190, 90, 40), np.uint8)
        for i, n in enumerate(nums):
            cv2.putText(img, str(n), (50 + i * 300, 220), cv2.FONT_HERSHEY_SIMPLEX, 4, (255, 255, 255), 14)
        try:
            a = self.ask('Two 3-digit numbers are drawn on the picture. Reply with JSON only: {"numbers": [left, right]}',
                         img, model=model, timeout=timeout)
            got = [int(x) for x in a.get("numbers", [])][:2]
            return got == nums, "" if got == nums else f"ответила {got}, а на картинке {nums}"
        except Exception as e:
            return False, str(e)[:200]


BATTLE = """You are the teacher of a Brawl Stars bot. Solo Showdown, 10 players, last one standing wins; place 1-4 gains trophies.
Brawler: {brawler}. A fast controller moves and shoots; you choose the tactic and direction.
Tactics: {tactics}
{pic}Battle map (32 columns, x to the right, y down): . floor, # wall, " bush, ~ poison gas, M we, E enemy, A ally, B power cube box
{map}
What we see: {see}
Current tactic: {tactic}.
Reply with JSON only: {{"tactic": "<one of the names>", "go": [x, y] or null, "reason": "<short, in Russian>"}}
"go" is a map cell to walk to when nobody is around: away from gas, towards boxes or bushes."""

COACH = """You are the coach of a Brawl Stars bot. Showdown, {mode}, place 1 is the best.
Brawler: {brawler}. The match is over: place {place}, lived {duration} s.
Tactics: {tactics}
Key moments (i = moment number, time in seconds, distances are fractions of the screen width):
{moments}
For each moment decide which tactic would have been better. Skip the moments where the bot was right.
Reply with JSON only: {{"moments": [{{"i": <number>, "better": "<tactic>"}}], "lesson": "<one short sentence in Russian: the main mistake>"}}"""


class Commander:
    def __init__(self):
        self.llm = LLM()
        self.nav = MenuNavigator(say)
        self.nav.save_shots = False
        self.state = {"started": time.time(), "sees": False, "why_blind": "", "model": "", "error": "", "doing": "запускаюсь"}
        self.coached = None
        self.last_battle = 0.0
        self.sct = None
        self.hwnd = None
        self.fast, self.lat = None, 0.0      # модель для боя и её среднее время ответа
        self.slow_until = 0.0
        self.coaching = None

    def put(self, **kw):
        self.state.update(kw, t=time.time())
        try:
            brain.jsave(STATE, self.state)
        except OSError:
            pass

    def heartbeat(self):
        while True:
            try:
                brain.jsave(ALIVE, {"t": time.time()})
            except OSError:
                pass
            time.sleep(5)

    def scene(self):
        s = brain.jload(P("scene.json"), {})
        return s if time.time() - s.get("t", 0) < 6 else None

    def in_battle(self):
        st = brain.jload(P("status.json"), {})
        try:
            fresh = time.time() - os.path.getmtime(P("status.json")) < 5
        except OSError:
            fresh = False
        return bool(fresh and st.get("in_battle"))

    def window(self):
        """Снимок окна игры с экрана (быстро и не грузит эмулятор)."""
        try:
            if self.sct is None:
                import mss
                from live_view import find_bluestacks
                self.sct, self.hwnd = (mss.MSS() if hasattr(mss, "MSS") else mss.mss()), find_bluestacks()[0]
            from live_view import client_rect
            return np.ascontiguousarray(np.asarray(self.sct.grab(client_rect(self.hwnd)))[:, :, :3])
        except Exception:
            self.sct = None
            return None

    # ---------- бой: совет ----------
    def battle(self, sc):
        # картинку в бою шлём, только если быстрая модель - та же, что видит
        img = self.window() if self.llm.sees and self.fast == (self.llm.cfg["vision_model"] or self.llm.cfg["model"]) else None
        cfg = brain.jload(P("config.json"), {})
        q = BATTLE.format(brawler=cfg.get("brawler"), tactics=json.dumps(TACTICS), map="\n".join(sc["map"]),
                          pic="The screenshot of the game is attached.\n" if img is not None else "",
                          see=json.dumps(sc["see"]), tactic=sc["tactic"])
        t0 = time.time()
        a = self.llm.ask(q, img, model=self.fast, timeout=15)
        tactic, go = a.get("tactic"), a.get("go")
        adv = {"t": sc["t"], "mode": tactic if tactic in brain.ACTIONS else None, "go": None, "reason": str(a.get("reason", ""))[:160]}
        rows, cols = len(sc["map"]), len(sc["map"][0]) if sc["map"] else 1
        if isinstance(go, list) and len(go) == 2 and all(isinstance(v, (int, float)) for v in go):
            x, y = int(go[0]), int(go[1])
            if 0 <= x < cols and 0 <= y < rows and sc["map"][y][x] not in "#~":       # в стену и газ не посылаем
                adv["go"] = [(x + 0.5) / cols, (y + 0.5) / rows]
        brain.jsave(P("advice.json"), adv)
        dt = time.time() - t0
        self.lat = 0.7 * self.lat + 0.3 * dt
        self.put(doing="советую в бою", advice=adv["reason"], tactic=adv["mode"], latency=round(dt, 1), error="")
        log({"event": "advice", "tactic": adv["mode"], "go": adv["go"], "reason": adv["reason"], "latency_s": round(dt, 2)})
        say(f"СОВЕТ: {brain.NAMES.get(adv['mode'], '?')} - {adv['reason']}")

    # ---------- после матча: разбор ----------
    def coach(self):
        eps = brain.with_places(brain.jlines(brain.EXP_PATH)[-3:], brain.jlines(brain.RESULTS_PATH)[-8:])
        if not eps:
            return
        e = eps[-1]
        if e["id"] == self.coached or time.time() - e["end"] > 600:
            return
        self.coached = e["id"]
        if any(l.get("id") == e["id"] for l in brain.jlines(brain.LESSONS_PATH)[-5:]):
            return
        S = e["steps"]
        # самое важное: где потеряли больше всего здоровья, и конец матча
        loss = [(S[i]["f"][0] - S[i + 1]["f"][0], i) for i in range(len(S) - 1)]
        keys = sorted({i for d, i in sorted(loss, reverse=True)[:5] if d > 0.08} | {len(S) - 1, max(0, len(S) - 2)})
        N = brain.FEATS

        def line(i):
            f = dict(zip(N, S[i]["f"]))
            nxt = f"{S[i + 1]['f'][0]:.2f}" if i + 1 < len(S) else "died or won"
            en = f"nearest enemy at {f['enemy_d'] * .6:.2f} with hp {f['enemy_hp']:.2f}, enemies {round(f['enemies'] * 4)}" if f["enemy"] else "no enemies"
            return (f"i={i}: t={S[i]['t']:.0f}s, our hp {f['hp']:.2f} -> {nxt}, {en}, " +
                    ("gas is near, " if f["gas"] > .6 else "") + ("box near, " if f["box"] else "") + f"tactic was {S[i]['a']}")
        self.put(doing=f"разбираю матч (место {e['raw']})")
        a = self.llm.ask(COACH.format(brawler=e["brawler"], place=e["raw"], mode="teams of two, 5 teams" if e["kind"] == "duo" else "solo, 10 players", duration=round(e["end"] - e["start"]),
                                      tactics=json.dumps(TACTICS), moments="\n".join(map(line, keys))))
        ms = [{"i": m["i"], "better": m["better"]} for m in a.get("moments", []) if isinstance(m, dict)
              and m.get("i") in keys and m.get("better") in brain.ACTIONS and m["better"] != S[m["i"]]["a"]]
        les = str(a.get("lesson", ""))[:200]
        brain.append(brain.LESSONS_PATH, {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "id": e["id"], "place": e["raw"], "moments": ms, "lesson": les})
        log({"event": "lesson", "place": e["raw"], "lesson": les, "moments": len(ms)})
        say(f"РАЗБОР: место {e['raw']}, ошибок {len(ms)}. {les}")
        self.put(doing="разобрал матч", lesson=les, error="")

    # ---------- руки ----------
    def use_hands(self, goal=None):
        self.put(doing="работаю руками: " + (goal or "незнакомый экран"))
        h = hands.Hands(self.nav, lambda q, im: self.llm.ask(q, im), sees=self.llm.sees, log=say)
        ok, what = h.run(goal, max_steps=12 if goal else 8, busy=self.in_battle)
        say(f"РУКИ: {'готово' if ok else 'не получилось'} - {what}")
        log({"event": "hands", "goal": goal, "ok": ok, "what": what})
        self.put(doing="готов", hands=("✓ " if ok else "✗ ") + what)

    def start(self):
        c = self.llm.cfg
        if not c["base_url"] or not c["model"] or not os.path.exists(KEY):
            self.put(error="не настроено: нужны адрес, модель и API-ключ")
            say("Заполни адрес, модель и ключ на вкладке «Командир».")
            return False
        for k in ("model", "vision_model", "fast_model"):
            if c[k]:
                try:
                    c[k] = self.llm.resolve(c[k]) or ("" if k == "fast_model" else c[k])
                except Exception as e:
                    say(f"Список моделей не получил: {e}")
        self.put(doing="проверяю связь с моделью", model=c["model"], error="")
        t0 = time.time()
        try:
            self.llm.ask('Connection test. Reply with JSON only: {"ok": true}')
        except Exception as e:
            self.put(error=f"нет связи с моделью: {e}")
            say(f"Нет связи с моделью: {e}")
            return False
        say(f"Связь есть: {c['model']}, {time.time() - t0:.1f} с")
        self.llm.sees, why = self.llm.check_eyes()
        say("ГЛАЗА: модель видит картинки - буду смотреть на экран" if self.llm.sees else
            f"ГЛАЗА: модель картинки не видит ({why}). Смотрю через бота: карта боя и надписи с экрана")
        # кто будет советовать в бою: меряем на настоящем вопросе
        q = BATTLE.format(brawler="shelly", tactics=json.dumps(TACTICS), map="\n".join(["." * 32] * 18), pic="",
                          see='{"hp": 0.6, "enemy_d": 0.2, "enemy_hp": 0.5, "enemies": 1}', tactic="auto")
        self.put(doing="меряю скорость модели")
        times = {m: self.llm.speed(m, q) for m in dict.fromkeys([c["model"], c["fast_model"]]) if m}
        for m, t in times.items():
            say(f"СКОРОСТЬ: {m} отвечает за {t:.1f} с" if t < 1e9 else f"СКОРОСТЬ: {m} не отвечает")
        self.fast = min(times, key=times.get)
        self.lat = times[self.fast]
        if self.lat > BATTLE_MAX_S:
            self.fast = None
            say("В бою советовать не буду: модель отвечает слишком долго. Разборы матчей, чат и руки работают.")
        else:
            say(f"В бою советует {self.fast}")
        self.put(sees=self.llm.sees, why_blind=why, model=c["vision_model"] or c["model"], doing="готов", error="",
                 fast=self.fast, quick=bool(self.llm.quick.get(c["model"])),
                 battle="" if self.fast else "в бою молчу: модель отвечает слишком долго")
        return True

    def tick(self):
        now = time.time()
        sc = self.scene() if self.in_battle() else None
        if sc:
            if self.fast and now > self.slow_until and now - self.last_battle > self.llm.cfg["battle_every_s"]:
                self.last_battle = now
                try:
                    self.battle(sc)
                except Exception:
                    self.slow_until = now + 30       # не успевает - минутку не дёргаем, чтобы не забивать сервер
                    raise
                if self.lat > BATTLE_MAX_S:
                    self.slow_until, self.lat = now + 60, BATTLE_MAX_S * 0.7
            if self.fast:
                return
        req = brain.jload(hands.REQ_PATH, {})
        if req:
            os.remove(hands.REQ_PATH)
            if now - req.get("t", 0) < 60:
                self.use_hands()
                return
        task = brain.jload(TASK, {})
        if task:
            os.remove(TASK)
            if now - task.get("t", 0) < 600 and task.get("goal"):
                self.use_hands(str(task["goal"])[:300])
                return
        # разбор - в отдельном потоке: умная модель думает долго, а советы в бою ждать не должны
        if self.coaching is None or not self.coaching.is_alive():
            self.coaching = threading.Thread(target=self.safe_coach, daemon=True)
            self.coaching.start()

    def safe_coach(self):
        try:
            self.coach()
        except Exception as e:
            self.put(error=f"разбор матча: {str(e)[:160]}")
            log({"event": "llm_error", "where": "coach", "error": str(e)[:300]})
            say(f"Разбор не получился: {str(e)[:160]}")
        time.sleep(2)

    def loop(self):
        hands.unlock()
        threading.Thread(target=self.heartbeat, daemon=True).start()
        say("Командир готов.")
        while True:
            try:
                self.tick()
            except Exception as e:
                self.put(error=str(e)[:200])
                log({"event": "llm_error", "error": str(e)[:300]})
                say(f"Ошибка: {str(e)[:160]}")
                hands.unlock()
                time.sleep(3)
            time.sleep(0.5)


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--look":      # приложение проверяет, видит ли модель картинки
        ok, why = LLM().check_eyes(sys.argv[2], timeout=90)
        print(json.dumps({"sees": ok, "why": why}, ensure_ascii=False))
        sys.exit(0)
    c = Commander()
    try:
        if c.start():
            c.loop()
    except KeyboardInterrupt:
        pass
