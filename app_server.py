"""BS Bot - приложение управления ботом.

Маленький локальный сервер (только 127.0.0.1) + окно Chrome в режиме приложения.
Всё управление здесь: запуск/остановка бота и командира, выбор версии бота, модели YOLO,
бойца, модели командира, чат с командиром, статистика побед и поражений.
Запуск: «BS Bot.bat» (или app.bat).
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import agent
import cardnames
import goals

ROOT = os.path.dirname(os.path.abspath(__file__))
BOOT = uuid.uuid4().hex      # по нему foreman.py замечает, что приложение перезапустили
PORT = 8765
APP = "6.9.4"                 # версия приложения: по ней узнаём, что в фоне осталась старая копия
PY = os.path.join(ROOT, "yolo-env", "Scripts", "python.exe")
if not os.path.exists(PY):
    PY = sys.executable.replace("pythonw.exe", "python.exe")
CFG = os.path.join(ROOT, "config.json")
CMD_CFG = os.path.join(ROOT, "commander.json")
KEY = os.path.join(ROOT, "api_key.txt")
HIST_DIR = os.path.join(ROOT, "config_history")
CREATE_NO_WINDOW = 0x08000000

VERSION_INFO = {
    "v1": "Первая рабочая: Шелли, простые правила (после запуска кликни по BlueStacks)",
    "v2.2": "Газ, кубки, прицельный супер (после запуска кликни по BlueStacks)",
    "v3.1": "Видит своё здоровье, отступает, не бьёт воздух (после запуска кликни по BlueStacks)",
    "v3.3": "Стартует сам, без упреждения",
    "v4.3": "Сам жмёт ИГРАТЬ / ИГРАТЬ СНОВА / Выйти",
    "v5": "Видит стены, дуэли, читает место в матче",
    "v5.1": "Выходит из газа, не топчется у стен, бьёт ящики, не стоит под ударом",
    "v5.2": "Всё из v5.1 + держится рядом с союзником в дуо/трио",
    "v5.3": "С друзьями сам жмёт «ГОТОВО» (F), не жмёт лишнего в лобби, в бою защищает союзника",
    "v5.4": "Враг рядом при мало здоровья - дерётся, а не бежит; видит врага вплотную",
    "v5.5": "Стабильная для долгой игры: засчитывает победы и кубки, не встаёт при низком FPS",
    "v5.6": "Не бьёт ящик через стену: меняет сторону и запоминает, как выглядят стены",
    "v6.0": "Учится на своих матчах, прячется в кустах; командир видит игру, учит и нажимает сам",
    "v6.1": "v6 с исправлениями: медленные модели, победы в паре, место 6",
    "v6.2": "Новое движение: идёт по маршруту в обход стен, не крутится; прыжок Эль Примо с упреждением",
    "v6.3": "Видит здоровье числом: на последних 1000 отходит лечиться; новый боец Джеки",
    "v6.4": "Видит кубики усиления и собирает их; Гас со щитом; бойцы разложены по классам",
    "v6.5": "Меню без остановок: нет «Играть снова» - сам выходит в лобби и жмёт Играть",
    "v6.6": "Гас: целится во врагов, держит дистанцию, не бьёт стены, щит на себя; меню: поднятая рука, серая кнопка, подарки",
    "v6.7": "Командир с целями: «запушь прайм на Гасе» - сам выбирает бойца, играет до 1000 и пишет отчёт",
    "v6.7.1": "Командир - настоящий ИИ: сам решает и пользуется инструментами; выбор бойца проверяет по экрану; понимает прайм",
    "v6.7.2": "Гас: меньше бьёт в стены и дёргается, не идёт к врагу за кубиком, уходит от невидимых врагов, не мечется в газу",
    "v6.7.3": "Доламывает начатый ящик, добивает раненого, а не меняет цель; правильно видит здоровье под щитом",
    "v6.7.4": "Новый танк Булл: дробовик в упор, супер-рывок к врагу, на добивание и для побега",
    "v6.8": "Командир выбирает любого бойца игры: сам читает имена на карточках, листает список и проверяет выбор",
    "v6.8.1": "Останавливается на прайме: кнопка «Запустить» продолжает цель, а не играет мимо неё",
    "v6.9": "Новый танк Фрэнк. Командир собирает награды и прокачивает бойцов, сам входит заново после обрыва связи",
    "v6.9.1": "Пуш до любого числа кубков: до 1500, до второго прайма, «ещё 200». Награды на дороге кубков, экран нового скина",
    "v6.9.2": "Пуш без остановки: «пушь Фрэнка без лимита» - играет, пока не скажешь «стоп»",
    "v6.9.3": "Новый боец Беа, первый снайпер: бьёт издалека и держит дистанцию",
    "v6.9.4": "Не стреляет в воздух: видит, готов ли супер и гаджет, и узнаёт ложных врагов на карте (самая новая)",
}
# семь классов бойцов, как в игре. Новый боец: положить presets/<id>.json и вписать сюда его класс
CLASSES = [("assassin", "Убийцы"), ("tank", "Танки"), ("marksman", "Снайперы"), ("damage", "Дамаг-диллеры"),
           ("artillery", "Артиллерия"), ("control", "Контроль"), ("support", "Поддержка")]
BRAWLER_CLASS = {"edgar": "assassin", "el_primo": "tank", "jacky": "tank", "bull": "tank", "frank": "tank", "bea": "marksman", "shelly": "damage", "gus": "support"}
BRAWLER_NAMES = {"shelly": "Шелли", "edgar": "Эдгар", "el_primo": "Эль Примо", "jacky": "Джеки", "bull": "Булл", "frank": "Фрэнк", "bea": "Беа", "gus": "Гас"}
KEEP_ON_SWITCH = ("mode", "auto_menus", "max_matches", "debug_shots", "preview_w", "follow_ally", "brain", "brain_control_every", "hp_flee")
MODES = ["auto", "aggressive", "defensive", "farm"]
BOUNDS = {
    "chase_factor": (0.4, 1.2), "retreat_factor": (0.0, 0.8), "fire_every": (0.2, 1.0),
    "gas_radius": (0.12, 0.40), "gas_danger": (0.06, 0.20), "wander_change": (1.0, 6.0),
    "hp_retreat": (0.2, 0.6), "hp_resume": (0.5, 0.9), "super_finish_hp": (0.2, 0.6),
    "super_engage_hp": (0.4, 1.0), "low_hp_weight": (0.0, 2.0), "fight_back_range": (0.12, 0.35),
}


# ---------------- файлы ----------------
def jload(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def jsave(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def jlines(path):
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def tail(path, n=200):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read().splitlines()[-n:]


def save_config(cfg, why):
    os.makedirs(HIST_DIR, exist_ok=True)
    if os.path.exists(CFG):
        shutil.copy(CFG, os.path.join(HIST_DIR, time.strftime("%Y%m%d_%H%M%S") + ".json"))
    jsave(CFG, cfg)
    with open(os.path.join(ROOT, "commander_log.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), "event": "config_changed",
                            "why": why}, ensure_ascii=False) + "\n")


# ---------------- процессы ----------------
class Proc:
    def __init__(self, name):
        self.name = name
        self.p = None
        self.out_path = os.path.join(ROOT, f"app_{name}_out.txt")
        self.started = None
        self.info = ""

    def running(self):
        return self.p is not None and self.p.poll() is None

    def start(self, args, env_extra=None, info=""):
        if self.running():
            return False, "уже запущен"
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", BS_ROOT=ROOT)
        env.update(env_extra or {})
        out = open(self.out_path, "w", encoding="utf-8")
        self.p = subprocess.Popen([PY, "-u"] + args, cwd=ROOT, env=env, stdout=out, stderr=subprocess.STDOUT,
                                  creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0)
        self.started, self.info = time.time(), info
        return True, "запущен"

    def stop(self, graceful_key=None):
        if not self.running():
            return False, "не запущен"
        if graceful_key and os.name == "nt":
            try:                                   # бот сам выходит по F9 и отпускает все клавиши
                import ctypes
                u = ctypes.windll.user32
                u.keybd_event(graceful_key, 0, 0, 0)
                time.sleep(0.2)
                u.keybd_event(graceful_key, 0, 2, 0)
                for _ in range(30):
                    if self.p.poll() is not None:
                        return True, "остановлен"
                    time.sleep(0.1)
            except Exception:
                pass
        self.p.terminate()
        return True, "остановлен (принудительно)"


BOT, CMD, GOAL = Proc("bot"), Proc("commander"), Proc("goal")


# ---------------- цели командира (goals.py, foreman.py) ----------------
def newest_version():
    v = [os.path.basename(d) for d in glob.glob(os.path.join(ROOT, "versions", "v*")) if os.path.isdir(d)]
    return max(v, key=lambda x: [int(n) for n in re.findall(r"\d+", x)], default="")


def my_brawlers():
    ids = [os.path.splitext(os.path.basename(p))[0] for p in sorted(glob.glob(os.path.join(ROOT, "presets", "*.json")))]
    return {b: BRAWLER_NAMES.get(b, b) for b in ids}


def goal_run(version="", yolo_name=""):
    """Запустить исполнителя активной цели."""
    d = goals.load()
    g = d["active"]
    if not g or GOAL.running():
        return
    yolo = sorted(os.path.basename(p) for p in glob.glob(os.path.join(ROOT, "models", "*.pt")))
    g.update(status="start", why=None, version=version or newest_version(), yolo=yolo_name or (yolo[-1] if yolo else ""))
    goals.save(d)
    goals.clear_ask()
    GOAL.start([os.path.join(ROOT, "foreman.py")], info=g["brawler"])


def goal_propose(who, target, note=""):
    names, d = my_brawlers(), goals.load()
    who = [b for b in who if b in names]
    if not who:
        return "Этого бойца я пока не умею. Сейчас умею: " + ", ".join(names.values()) + ". Новых научусь заводить в v6.9."
    if target < 1:
        return "Не понял, до скольки кубков играть. Напиши, например: «запушь Гаса до 1000»."
    new = [goals.new_goal(b, target) for b in who]
    label = ", ".join(names[b] for b in who)
    if d["active"] and d["active"]["status"] != "proposed":
        have = {(q["brawler"], q["target"]) for q in d["queue"] + [d["active"]]}
        new = [n for n in new if (n["brawler"], n["target"]) not in have]
        d["queue"] += new
        goals.save(d)
        return f"Добавил в очередь: {label}, до {target} кубков." if new else "Такая цель уже есть."
    d["active"], d["queue"] = new[0], new[1:]
    goals.save(d)
    prime = " (прайм)" if target == goals.PRIME else ""
    return (f"План: {label}, до {target} кубков{prime}.\n1. Доиграю текущий матч и выйду в лобби.\n2. Выберу бойца и прочитаю его кубки.\n"
            f"3. Буду играть столкновение, пока не наберу {target}.\n4. Проверю число в лобби и напишу отчёт.\n"
            f"Ничего не покупаю и не улучшаю.{note} Мышь и клавиатуру во время игры не трогай.\nНачинаю?")


def goal_control(cmd, text=""):
    """yes / no / pause / resume / cancel / status -> ответ в чат или None (не про цели)."""
    d = goals.load()
    g, names = d["active"], my_brawlers()
    if cmd == "status":
        return goals.describe(d, names)
    if not g:
        return None
    if cmd == "yes" and g["status"] == "proposed" or cmd == "resume" and g["status"] in ("paused", "proposed"):
        if re.search(r"боец\s+выбран|уже\s+выбр", text.lower()):
            g["selected"] = True
            goals.save(d)
        goal_run()
        return f"Начинаю: {names.get(g['brawler'], g['brawler'])}, {goals.aim(g)}. Буду писать сюда, как идут дела."
    if cmd == "no" and g["status"] == "proposed" or cmd == "cancel" and not GOAL.running():
        d["active"], d["queue"] = None, []
        goals.save(d)
        return "Хорошо, цель снял."
    if cmd in ("pause", "cancel") and GOAL.running():
        goals.ask_stop(cmd)
        return "Понял. Доиграю матч (чтобы не терять кубки) и остановлюсь."
    if cmd == "resume":
        return "Я и так играю. " + goals.describe(d, names)
    if cmd == "pause":
        return "Цель и так на паузе."
    return None


# ---------------- агент: модель решает, инструменты делают (agent.py) ----------------
def class_names():
    names = dict(CLASSES)
    return {b: names.get(c, c) for b, c in BRAWLER_CLASS.items()}


def mentioned(text):
    """Каких бойцов назвал владелец: по имени, по классу («на каждом танке») или всех сразу."""
    t, names = text.lower().replace("ё", "е"), my_brawlers()
    who = cardnames.mentioned(text)                  # любой боец игры, не только те, кем умеем играть
    for c, rx in goals.CLASS_WORDS.items():
        if re.search(rx, t):
            who += [b for b in names if BRAWLER_CLASS.get(b) == c and b not in who]
    if not any(re.search(rx, t) for rx in goals.CLASS_WORDS.values()) and re.search(r"\bвсех\b|кажд(ом|ого|ый) бойц|все(м|х)? бойц", t):
        who = list(names)
    return who


def foreman_once(*args, timeout=240):
    """Разовое дело исполнителя: выбрать бойца или посмотреть на экран. Ответ - JSON последней строкой."""
    # Вывод - в файл, а не в трубу: исполнитель может запустить службу adb, она живёт дальше и держит трубу открытой,
    # и приложение ждало бы её 15 минут, хотя работа давно сделана. Заодно остаётся журнал: что нажимали.
    out = os.path.join(ROOT, "app_once_out.txt")
    with open(out, "wb") as f:
        p = subprocess.Popen([PY, "-u", os.path.join(ROOT, "foreman.py"), *args], cwd=ROOT, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT,
                             env=dict(os.environ, BS_ROOT=ROOT, PYTHONIOENCODING="utf-8"), creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0)
        try:
            p.wait(timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            return {"ok": False, "error": f"не уложился в {timeout} секунд и остановился. Посмотри на экран игры, на чём застрял"}
    with open(out, encoding="utf-8", errors="replace") as f:
        lines = f.read().strip().splitlines()
    for line in reversed(lines[-5:]):
        try:
            r = json.loads(line)
            if isinstance(r, dict):
                return r
        except ValueError:
            continue
    return {"ok": False, "error": "исполнитель не ответил: " + " ".join(lines[-3:])[-200:]}


def tool_push(a):
    b, names, d = a["brawler"], my_brawlers(), goals.load()

    def num(v):
        try:
            return int(float(str(v).strip().lstrip("+") or 0))
        except ValueError:
            return 0
    more, target = num(a.get("more")), num(a.get("cups")) or goals.PRIME
    if more < 0 or target < 1:
        return {"ok": False, "error": "кубки можно только набирать: число должно быть больше нуля"}
    g, endless = d["active"], bool(a.get("endless")) and not a.get("cups") and not more
    if endless:
        target = 0
    if g and GOAL.running() and g["brawler"] == b and g["status"] in goals.RUN and bool(g.get("endless")) != endless:
        # тот же боец уже играет: меняем цель на ходу, останавливать бой незачем
        g.update(endless=endless, target=target if not more else 0, more=more or None)
        if more:
            g["base"] = g["first"] = None
        goals.save(d)
        return {"ok": True, "text": f"цель поменял на ходу: {names[b]}, {goals.aim(g)}. Бот уже играет"}
    if g and GOAL.running() and g.get("endless") and g["brawler"] != b:
        return {"ok": False, "error": f"сейчас {names.get(g['brawler'])} пушится без остановки, и очередь до другого бойца не дойдёт. Пусть владелец сначала напишет «стоп»"}
    if g and not more and bool(g.get("endless")) == endless and g["brawler"] == b and g["target"] == target and g["status"] in goals.OPEN:
        if GOAL.running():
            return {"ok": True, "text": "эта цель уже выполняется. " + goals.describe(d, names)}
        goal_run()
        return {"ok": True, "text": f"продолжаю прежнюю цель: {names[b]}, {goals.aim(g)}"}
    new = goals.new_goal(b, target, more or None, endless)
    aim = goals.aim(new)
    if g and GOAL.running():
        if any(q["brawler"] == b and (q["target"], q.get("more")) == (new["target"], new["more"]) for q in d["queue"]):
            return {"ok": True, "text": f"{names[b]} ({aim}) уже стоит в очереди"}
        d["queue"].append(new)
        goals.save(d)
        return {"ok": True, "text": f"{names[b]} ({aim}) поставлен в очередь, сейчас выполняется {names.get(g['brawler'])}"}
    d["active"] = new                             # прежняя цель стояла на паузе или ждала ответа - новая важнее
    goals.save(d)
    goal_run()
    return {"ok": True, "text": f"цель принята: {names[b]}, {aim if more or endless else 'до ' + aim}. Работа только началась: сейчас будет выход в лобби, выбор бойца и "
            "проверка, потом бои. Боец ещё НЕ выбран, о каждом шаге придёт отдельное сообщение. Мышь и клавиатуру не трогать"}


def tool_select(a):
    if GOAL.running():
        return {"ok": False, "error": "сейчас выполняется цель, боец занят. Сначала поставь её на паузу"}
    r = foreman_once("--select", a["brawler"], timeout=420)
    if r.get("ok"):
        n = cardnames.ALL.get(a["brawler"], a["brawler"])
        r["text"] = f"боец {n} выбран в игре и проверен по экрану" + (f", всего кубков {r['cups']}" if r.get("cups") is not None else "") + (f" (в игре это {goals.primes(r['cups'])})" if (r.get("cups") or 0) >= goals.PRIME else "")
    if r.get("ok") and not r.get("plays"):
        r["text"] += ". Играть за него бот пока не умеет: нет настроек боя, поэтому запускать бота с ним не стоит. Скажи об этом владельцу"
    return r


def tool_goal(a):
    act = str(a.get("action"))
    if act not in ("pause", "resume", "cancel"):
        return {"ok": False, "error": "action бывает pause, resume или cancel"}
    d = goals.load()
    if not d["active"]:
        return {"ok": False, "error": "сейчас цели нет"}
    if act == "resume" and GOAL.running():
        return {"ok": True, "text": "цель и так выполняется"}
    if act == "pause" and not GOAL.running():
        return {"ok": True, "text": "цель и так на паузе"}
    return {"ok": True, "text": goal_control(act, LAST["message"])}


def tool_status(a):
    s = stats()
    b = jload(CFG, {}).get("brawler")
    last = s["recent"][:8]
    day = [r for r in jlines(os.path.join(ROOT, "results.jsonl")) if str(r.get("t", "")).startswith(time.strftime("%Y-%m-%d"))]
    return {"ok": True, "goal": goals.describe(goals.load(), my_brawlers()), "bot_running": BOT.running(),
            "brawler_in_bot": my_brawlers().get(b, b), "последние места": [r["place"] for r in last],
            "матчей сегодня": len(day), "побед сегодня": sum(r["place"] == 1 for r in day), "кубков за сутки": s["all"].get("cups_day"),
            "кубков за час": s["all"].get("cups_hour"), "матчей за всё время": s["all"]["n"], "побед за всё время": s["all"].get("wins")}


def tool_style(a):
    cfg = jload(CFG, {})
    ch = clamp(a.get("params"))
    if a.get("mode") in MODES:
        ch["mode"] = a["mode"]
    if not ch:
        return {"ok": False, "error": f"mode бывает {', '.join(MODES)}"}
    cfg.update(ch)
    save_config(cfg, f"чат с командиром: {ch}")
    return {"ok": True, "text": f"настройки применены: {ch}"}


def busy():
    if GOAL.running() or BOT.running():
        return {"ok": False, "error": "сейчас идёт игра, в меню лезть нельзя. Сначала поставь цель на паузу, потом повтори"}
    return None


def tool_rewards(a):
    return busy() or foreman_once("--rewards", timeout=900)


def tool_upgrade(a):
    return busy() or foreman_once("--upgrade", a["brawler"], a["what"], str(a.get("level") or 11), timeout=600)


PLACES = [("pass", r"бра[ву]л+ ?пас|brawl ?pass"), ("road", r"дорог\w* (кубк|славы|троф)|пут\w* к слав"), ("quests", r"квест|задани"),
          ("daily", r"ежедневн|серия"), ("list", r"список бойц|\bбойцы\b"), ("lobby", r"лобби|главн")]


def menu_walk(task):
    """Свободная прогулка по меню: модель сама решает, что нажать, запреты (магазин, гемы, цены, бой) проверяет код."""
    import hands
    import menus

    def ask(q, _img):
        t = llm_chat([{"role": "user", "content": q}], 60)
        i = t.find("{")
        return json.JSONDecoder().raw_decode(t[i:])[0] if i >= 0 else {}
    nav = menus.MenuNavigator(lambda t: None)
    nav.save_shots = False
    h = hands.Hands(nav, ask, sees=False, log=lambda t: agent_log({"event": "menu", "text": t}))
    _, what = h.run(task, max_steps=10, busy=lambda: BOT.running() or GOAL.running())
    r = foreman_once("--look", timeout=60)
    return {"ok": True, "text": f"походил по меню. {what}", "сейчас на экране": r.get("texts"), "экран": r.get("screen"),
            "note": "картинку ты не видишь. Скажи владельцу, где остановился, и не утверждай, что всё получилось"}


def tool_menu(a):
    task = str(a.get("task") or "").strip()[:300]
    if not task:
        return {"ok": False, "error": "не сказано, что сделать"}
    if re.search(r"наград|забери|собери", task.lower()):
        return tool_rewards({})
    b = busy()
    if b:
        return b
    place = next((k for k, rx in PLACES if re.search(rx, task.lower())), None)
    if place and len(task) < 60:
        r = foreman_once("--open", place, timeout=240)
        return r | ({"text": "открыл, вот что там написано (буквы могут быть с ошибками)"} if r.get("ok") else {})
    if re.search(r"бойц|выбра|брав?лер|играть|матч|бой\b", task.lower()) or mentioned(task):
        return {"ok": False, "error": "бойца выбирает select_brawler, играет push, прокачивает upgrade. menu - только ходить по меню"}
    return menu_walk(task)


AGENT_TOOLS = {"push": tool_push, "select_brawler": tool_select, "goal": tool_goal, "status": tool_status,
               "rewards": tool_rewards, "upgrade": tool_upgrade,
               "look": lambda a: foreman_once("--look", timeout=60), "style": tool_style, "menu": tool_menu}


def agent_state():
    cfg, d, s = jload(CFG, {}), goals.load(), stats()
    a, last = s["all"], s["recent"][:6]
    return ((goals.describe(d, my_brawlers()) if d["active"] else "Цели нет.") + f" Бот {'играет' if BOT.running() else 'выключен'}. "
            f"Последние места: {', '.join(str(r['place']) for r in last) or 'нет данных'}. Кубков за сутки: {a.get('cups_day') if a.get('cups_day') is not None else 'нет данных'}. "
            f"В настройках бота боец {my_brawlers().get(cfg.get('brawler'), '?')}, стиль {cfg.get('mode')}. "
            "Кто выбран в самой игре, без look или select_brawler не известно.")


def agent_log(rec):
    with open(os.path.join(ROOT, "commander_log.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(dict(rec, t=time.strftime("%Y-%m-%d %H:%M:%S")), ensure_ascii=False) + "\n")


LAST = {"message": ""}        # что владелец написал только что: «боец выбран» означает, что выбирать не надо
SAID = {}                     # номер новости -> слова модели


def narrator():
    """Новости исполнителя рассказывает модель. Не ответила или переврала - показываем сам факт."""
    seen = None
    while True:
        time.sleep(1)
        try:
            for n in goals.load()["news"]:
                if seen is None or n["id"] <= seen or n["id"] in SAID:
                    continue
                SAID[n["id"]] = agent.narrate(lambda m: llm_chat(m, 60), n["text"], my_brawlers().values())
            seen = max([seen or 0] + [n["id"] for n in goals.load()["news"]]) if seen is None else seen
        except Exception:
            pass


def goal_state():
    d = goals.load()
    g = d["active"]
    return {"active": None if not g else dict(g, name=my_brawlers().get(g["brawler"], g["brawler"]), sum=goals.summary(g)), "queue": d["queue"],
            # новость, которую модель ещё пересказывает, придержим (не дольше минуты)
            "news": [dict(n, text=SAID.get(n["id"], n["text"])) for n in d["news"][-10:]
                     if n["id"] in SAID or time.time() - time.mktime(time.strptime(n["t"], "%Y-%m-%d %H:%M:%S")) > 65], "running": GOAL.running(), "text": goals.describe(d, my_brawlers())}


def goal_on_start(req):
    """Нажали «Запустить бота», а на этого же бойца есть цель на паузе - продолжаем цель. Раньше бот просто играл мимо
    неё и не остановился на прайме. -> текст для владельца или None (цели нет, играем просто так)."""
    if req.get("by") == "goal":
        return None
    for _ in range(40):                            # исполнитель ещё ставит паузу после «Стоп»
        g = goals.load()["active"]
        if not GOAL.running() or not g or g["status"] in goals.RUN:
            break
        time.sleep(0.5)
    if not g:
        return None
    nm = my_brawlers().get(g["brawler"], g["brawler"])
    if GOAL.running():
        return f"и так выполняет цель: {nm}, {goals.aim(g)}"
    if g["status"] != "paused" or jload(CFG, {}).get("brawler") != g["brawler"]:
        return None
    d = goals.load()
    goals.news(d, f"Продолжаю цель: {nm}, {goals.aim(g)}. Дойду до неё и остановлюсь. Нужно играть без цели - нажми «Снять цель».")
    goals.save(d)
    goal_run(os.path.basename(str(req.get("version") or "")), os.path.basename(str(req.get("yolo") or "")))
    return f"продолжает цель: {nm}, {goals.aim(g)}"


def goal_close_reached():
    """Цель стояла на паузе, а кубки уже набраны (бота включали мимо цели): останавливаем бота и пишем отчёт."""
    d = goals.load()
    g = d["active"]
    if not g or g["status"] != "paused" or GOAL.running():
        return False
    r = goals.reached(g)
    if not r:
        return False
    same = jload(CFG, {}).get("brawler") == g["brawler"]
    if BOT.running() and same:
        if jload(os.path.join(ROOT, "status.json"), {}).get("in_battle"):
            return False                           # бой доигрываем, новый бот уже не начнёт (goals.hold)
        BOT.stop(graceful_key=0x78)
    ts, rows = r
    nm, best = my_brawlers().get(g["brawler"], g["brawler"]), goals.estimate(g)
    s = goals.summary(g, rows)
    mins = round((ts - g["started"]) / 60) if g.get("started") else 0
    over = len(goals.results_since(g["brawler"], g.get("started") or 0)) - len(rows)
    text = (f"{goals.title(g['target'])}! {nm}: было {g['first']}, цель {g['target']} набрал в "
            f"{time.strftime('%H:%M', time.localtime(ts))}. Матчей: {s['matches']}, побед: {s['wins']}. Времени ушло: {mins // 60} ч {mins % 60} мин.")
    if over > 0:
        text += f" После этого сыграл ещё матчей: {over}, теперь {best}. Цель закрыл."
    d = goals.load()
    goals.news(d, text)
    d["history"].append(dict(d["active"], status="done", ended=ts, result=dict(s, cups=best)))
    d["active"] = d["queue"].pop(0) if d["queue"] else None
    if d["active"]:
        d["active"].update(status="paused", why="ждёт, пока ты запустишь бота")
    goals.save(d)
    return True


def goal_watch():
    while True:
        time.sleep(5)
        try:
            goal_close_reached()
        except Exception as e:
            print(f"проверка цели: {type(e).__name__}: {e}")


def goal_after_restart():
    """Приложение закрывали посреди цели - ставим её на паузу: само без спроса клавиатуру не займёт."""
    d = goals.load()
    if d["active"] and d["active"]["status"] in goals.RUN + ("stopping",):
        d["active"].update(status="paused", why="приложение перезапускалось", selected=False)
        goals.news(d, "Приложение перезапускалось, цель на паузе. Напиши «продолжи», и я пойду дальше.")
        goals.save(d)


# ---------------- командир: сервер моделей ----------------
def cmd_settings():
    c = jload(CMD_CFG, {})
    return c.get("base_url", ""), c.get("model", ""), (open(KEY, encoding="utf-8").read().strip() if os.path.exists(KEY) else "")


def llm_models():
    base, _, key = cmd_settings()
    req = urllib.request.Request(base.rstrip("/") + "/api/models", headers={"Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.loads(r.read().decode())
    models = data.get("data", data) if isinstance(data, dict) else data
    return [{"id": m.get("id"), "name": m.get("name") or m.get("id")} for m in models if isinstance(m, dict) and m.get("id")]


def llm_chat(messages, timeout=180):
    base, model, key = cmd_settings()
    body = {"model": model, "messages": messages, "temperature": 0.3, "stream": False}
    if CMD.running() and jload(os.path.join(ROOT, "commander_state.json"), {}).get("quick"):
        body["chat_template_kwargs"] = {"enable_thinking": False}      # командир проверил: так модель отвечает быстрее
    jsave(os.path.join(ROOT, "chat_busy.json"), {"until": time.time() + timeout})    # командир на это время уступает модель
    try:
        return _llm_chat(base, key, body, timeout)
    except (TimeoutError, urllib.error.URLError) as e:
        if isinstance(e, urllib.error.HTTPError):
            raise RuntimeError(f"сервер ответил {e.code}: {e.read().decode(errors='replace')[:200]}") from None
        raise RuntimeError(f"модель {model} не ответила за {timeout} с. Она слишком медленная или сервер занят - выбери другую") from None
    finally:
        jsave(os.path.join(ROOT, "chat_busy.json"), {"until": 0})


def _llm_chat(base, key, body, timeout):
    req = urllib.request.Request(base.rstrip("/") + "/api/chat/completions", data=json.dumps(body).encode(),
                                 method="POST", headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode())
    text = data["choices"][0]["message"]["content"]
    return text.split("</think>")[-1].strip()


def clamp(params):
    out = {}
    for k, v in (params or {}).items():
        if k in BOUNDS and isinstance(v, (int, float)):
            lo, hi = BOUNDS[k]
            out[k] = round(min(hi, max(lo, float(v))), 3)
    return out


def brief_learning():
    r = jload(os.path.join(ROOT, "brain_report.json"), {})
    return {k: r.get(k) for k in ("episodes", "learn", "control", "note")} | {
        "table": [f"{x['name']}: {x['action']}" for x in r.get("table", []) if x.get("learned")],
        "last_lessons": [l.get("lesson") for l in jlines(os.path.join(ROOT, "lessons.jsonl"))[-3:]]}


def learning():
    """Всё для вкладки «Обучение»."""
    mem = jload(os.path.join(ROOT, "hands_memory.json"), [])
    cst = jload(os.path.join(ROOT, "commander_state.json"), {})
    cfg = jload(CFG, {})
    return {"app": APP, "report": jload(os.path.join(ROOT, "brain_report.json"), {}),
            "on": cfg.get("brain", True), "every": cfg.get("brain_control_every", 4),
            "lessons": jlines(os.path.join(ROOT, "lessons.jsonl"))[-12:][::-1],
            "hands": [h for h in jlines(os.path.join(ROOT, "hands_log.jsonl"))[-14:]][::-1],
            "memory": [{"text": m.get("text"), "ok": m.get("ok"), "fail": m.get("fail"), "t": m.get("t")} for m in mem][::-1][:30],
            "commander": cst if CMD.running() else {}}


def look_test(ver, model):
    """Видит ли модель картинки: командир показывает ей два числа и просит прочитать."""
    script = os.path.join(ROOT, "versions", os.path.basename(ver or "v6.0"), "commander.py")
    r = subprocess.run([PY, script, "--look", model], cwd=ROOT, env=dict(os.environ, BS_ROOT=ROOT, PYTHONIOENCODING="utf-8"),
                       capture_output=True, timeout=120, creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0)
    lines = r.stdout.decode("utf-8", "replace").strip().splitlines()
    return json.loads(lines[-1]) if lines else {"sees": False, "why": r.stderr.decode("utf-8", "replace")[-200:]}


def chat(history, message):
    """Сообщение владельца -> ответ модели. Все действия - через инструменты, их видно в applied."""
    LAST["message"] = message
    ag = agent.Agent(lambda m: llm_chat(m), AGENT_TOOLS, my_brawlers(), class_names(), mentioned, agent_state, agent_log, everyone=cardnames.ALL)
    try:
        reply, did = ag.run(history, message)
    except RuntimeError as e:
        raise RuntimeError(f"{e}. Кнопки «Пауза» и «Снять цель» работают и без модели") from None
    return reply, [{"tool": t, "args": a, "ok": bool(r.get("ok")), "error": r.get("error")} for t, a, r in did]


# ---------------- статистика ----------------
def stats():
    res = jlines(os.path.join(ROOT, "results.jsonl"))
    by = {}
    for r in res:
        by.setdefault(r.get("brawler") or "?", []).append(r)

    def good(r):                      # в паре всего 5 мест, там хорошо - это топ-2
        return r["place"] <= (2 if r.get("kind") == "duo" else 4)

    def agg(rows):
        n = len(rows)
        if not n:
            return {"n": 0}
        pl = [r["place"] for r in rows]
        now = time.time()

        def cups(sec):
            """Сумма изменений кубков за последние sec секунд (None - ещё нет данных)."""
            d = []
            for r in rows:
                try:
                    if "delta" in r and now - time.mktime(time.strptime(r["t"], "%Y-%m-%d %H:%M:%S")) <= sec:
                        d.append(r["delta"])
                except (KeyError, ValueError):
                    pass
            return sum(d) if d else None
        return {"cups_hour": cups(3600), "cups_day": cups(86400),
                "trophies": next((r["trophies"] for r in reversed(rows) if "trophies" in r), None),
                "total": next((r["total"] for r in reversed(rows) if "total" in r), None),
                "n": n, "wins": sum(p == 1 for p in pl), "top4": sum(map(good, rows)),
                "losses": n - sum(map(good, rows)), "avg": round(sum(pl) / n, 2),
                "hist": [sum(p == i for p in pl) for i in range(1, 11)]}
    return {"all": agg(res), "by": {b: agg(r) for b, r in by.items()},
            "recent": res[-25:][::-1], "names": BRAWLER_NAMES}


# ---------------- состояние для интерфейса ----------------
def state():
    cfg = jload(CFG, {})
    base, model, key = cmd_settings()
    vers = sorted(os.path.basename(d) for d in glob.glob(os.path.join(ROOT, "versions", "*")) if os.path.isdir(d))
    return {
        "app": APP, "boot": BOOT,
        "bot": {"running": BOT.running(), "info": BOT.info, "since": BOT.started},
        "commander": {"running": CMD.running(), "since": CMD.started},
        "status": jload(os.path.join(ROOT, "status.json"), {}),
        "status_age": time.time() - os.path.getmtime(os.path.join(ROOT, "status.json")) if os.path.exists(os.path.join(ROOT, "status.json")) else None,
        "config": {k: cfg.get(k) for k in ("brawler", "mode", "max_matches", "hp_retreat", "attack_range", "follow_ally", "brain")},
        "versions": [{"id": v, "info": VERSION_INFO.get(v, "")} for v in vers],
        "yolo_models": sorted(os.path.basename(p) for p in glob.glob(os.path.join(ROOT, "models", "*.pt"))),
        "classes": [{"id": i, "name": n} for i, n in CLASSES],
        "brawlers": [{"id": os.path.splitext(os.path.basename(p))[0],
                      "class": BRAWLER_CLASS.get(os.path.splitext(os.path.basename(p))[0], ""),
                      "name": BRAWLER_NAMES.get(os.path.splitext(os.path.basename(p))[0], os.path.splitext(os.path.basename(p))[0])}
                     for p in sorted(glob.glob(os.path.join(ROOT, "presets", "*.json")))],
        "cmd": {"base_url": base, "model": model, "key_set": bool(key),
                "vision_model": jload(CMD_CFG, {}).get("vision_model", ""),
                "fast_model": jload(CMD_CFG, {}).get("fast_model", "qwen38-4b-distilled")},
    }


def set_brawler(b):
    pre = os.path.join(ROOT, "presets", b + ".json")
    if not os.path.exists(pre):
        raise ValueError("нет такого бойца")
    old, new = jload(CFG, {}), jload(pre, {})
    for k in KEEP_ON_SWITCH:
        if k in old:
            new[k] = old[k]
    jsave(CFG, new)


# ---------------- HTTP ----------------
class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if "json" in ctype or "html" in ctype else ""))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _ok_origin(self):
        # API отвечает только нашей странице: чужой сайт не может послать этот заголовок
        return self.headers.get("X-BSBOT") == "1"

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            with open(os.path.join(ROOT, "app_ui.html"), "rb") as f:
                return self._send(200, f.read(), "text/html")
        if not self._ok_origin():
            return self._send(403, {"error": "forbidden"})
        try:
            if path == "/api/state":
                return self._send(200, state())
            if path == "/api/learning":
                return self._send(200, learning())
            if path == "/api/goal":
                return self._send(200, goal_state())
            if path == "/api/stats":
                return self._send(200, stats())
            if path == "/api/logs":
                return self._send(200, {"bot": tail(os.path.join(ROOT, "bot_log.txt"), 150),
                                        "bot_out": tail(BOT.out_path, 40),
                                        "commander": tail(CMD.out_path, 120)})
            if path == "/api/models":
                return self._send(200, {"models": llm_models()})
        except Exception as e:
            return self._send(200, {"error": str(e)})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._ok_origin():
            return self._send(403, {"error": "forbidden"})
        n = int(self.headers.get("Content-Length") or 0)
        try:
            req = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            req = {}
        path = self.path
        try:
            if path == "/api/bot/start":
                note = goal_on_start(req)
                if note:
                    return self._send(200, {"ok": True, "msg": note, "goal": True})
                ver = req.get("version") or "v5"
                script = os.path.join(ROOT, "versions", ver, "bot.py")
                if not os.path.exists(script):
                    script = os.path.join(ROOT, "bot.py")
                env = {}
                if req.get("yolo"):
                    env["BS_MODEL"] = os.path.join(ROOT, "models", os.path.basename(req["yolo"]))
                ok, msg = BOT.start([script], env, info=f"{ver}, {req.get('yolo') or 'bs_v1.pt'}")
                return self._send(200, {"ok": ok, "msg": msg})
            if path == "/api/goal":
                return self._send(200, {"reply": goal_control(str(req.get("cmd"))) or "Сейчас цели нет."})
            if path == "/api/bot/stop":
                if req.get("by") != "goal" and GOAL.running():
                    goals.ask_stop("pause")                # выключили руками - значит, и цель на паузу
                ok, msg = BOT.stop(graceful_key=0x78)
                return self._send(200, {"ok": ok, "msg": msg})
            if path == "/api/commander/start":
                # у v6 свой командир (учитель), у старых версий - прежний
                own = os.path.join(ROOT, "versions", os.path.basename(req.get("version") or ""), "commander.py")
                ok, msg = CMD.start([own if req.get("version") and os.path.exists(own) else os.path.join(ROOT, "commander.py")])
                return self._send(200, {"ok": ok, "msg": msg})
            if path == "/api/commander/stop":
                ok, msg = CMD.stop()
                return self._send(200, {"ok": ok, "msg": msg})
            if path == "/api/brawler":
                set_brawler(req["brawler"])
                return self._send(200, {"ok": True})
            if path == "/api/config":
                cfg = jload(CFG, {})
                if "max_matches" in req:
                    cfg["max_matches"] = max(0, int(req["max_matches"]))
                if "follow_ally" in req:
                    cfg["follow_ally"] = bool(req["follow_ally"])
                if "brain" in req:
                    cfg["brain"] = bool(req["brain"])
                if req.get("mode") in MODES:
                    cfg["mode"] = req["mode"]
                jsave(CFG, cfg)
                return self._send(200, {"ok": True})
            if path == "/api/commander/settings":
                c = jload(CMD_CFG, {})
                if req.get("base_url"):
                    u = req["base_url"].strip()
                    m = re.match(r"(https?://[^/]+)", u)       # ссылка на чат -> только адрес сервера
                    c["base_url"] = m.group(1) if m else u
                if req.get("model"):
                    c["model"] = req["model"].strip()
                if "fast_model" in req:
                    c["fast_model"] = str(req["fast_model"] or "").strip()
                if "vision_model" in req:
                    c["vision_model"] = str(req["vision_model"] or "").strip()
                jsave(CMD_CFG, c)
                if req.get("api_key"):
                    with open(KEY, "w", encoding="utf-8") as f:
                        f.write(req["api_key"].strip())
                return self._send(200, {"ok": True})
            if path == "/api/commander/look":
                return self._send(200, look_test(req.get("version"), str(req.get("model") or "")))
            if path == "/api/chat":
                reply, applied = chat(req.get("history") or [], req.get("message", ""))
                return self._send(200, {"reply": reply, "applied": applied})
        except Exception as e:
            return self._send(200, {"ok": False, "error": str(e)})
        self._send(404, {"error": "not found"})


def open_window():
    url = f"http://127.0.0.1:{PORT}/"
    chrome = None
    for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
              os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")):
        if os.path.exists(p):
            chrome = p
            break
    if chrome:      # окно-приложение без адресной строки
        subprocess.Popen([chrome, f"--app={url}", "--window-size=1180,820",
                          f"--user-data-dir={os.path.join(ROOT, '.app_profile')}"])
    else:
        import webbrowser
        webbrowser.open(url)


class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"      # в Windows иначе два приложения сядут на один порт, и ответит старое
    restart = False


def watch_update(srv, born):
    """Файл приложения обновился, а оно работает в фоне со старым кодом - перезапускаемся (когда всё выключено)."""
    while True:
        time.sleep(3)
        try:
            if os.path.getmtime(__file__) > born and not BOT.running() and not CMD.running() and not GOAL.running():
                time.sleep(2)                                      # дождаться, пока файл допишется
                with open(__file__, encoding="utf-8") as f:
                    compile(f.read(), __file__, "exec")            # битый файл не запускаем
                srv.restart = True
                srv.shutdown()                                     # main() запустит новую копию
                return
        except (OSError, SyntaxError):
            pass


def replace_old_server():
    """На порту сидит прошлая копия приложения со старым кодом (окно закрыли, а она живёт). Если бот не играет -
    останавливаем её и занимаем место. True - место свободно."""
    def old(path, body=None):
        req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=None if body is None else json.dumps(body).encode(),
                                     headers={"X-BSBOT": "1", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read().decode())
    try:
        st = old("/api/state")
        if st.get("app") == APP or st.get("bot", {}).get("running"):
            return False                           # такая же версия или бот сейчас играет - не трогаем
        if st.get("commander", {}).get("running"):
            old("/api/commander/stop", {})
    except Exception:
        return False                               # это не наше приложение
    try:
        if os.name == "nt":
            out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, creationflags=CREATE_NO_WINDOW).stdout.decode("ascii", "replace")
            pids = {l.split()[-1] for l in out.splitlines() if len(l.split()) >= 5 and l.split()[1] == f"127.0.0.1:{PORT}"
                    and l.split()[2] in ("0.0.0.0:0", "*:*")}
            for pid in pids:
                if pid.isdigit() and int(pid) not in (0, os.getpid()):
                    subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True, creationflags=CREATE_NO_WINDOW)
        else:
            subprocess.run(["fuser", "-k", f"{PORT}/tcp"], capture_output=True)
        time.sleep(1.0)
        return True
    except Exception:
        return False


def main():
    born = time.time()
    try:
        for i in range(20 if "--restart" in sys.argv else 1):
            try:
                srv = Server(("127.0.0.1", PORT), H)
                break
            except OSError:
                if "--restart" not in sys.argv and replace_old_server():
                    srv = Server(("127.0.0.1", PORT), H)
                    break
                if i == 19 or "--restart" not in sys.argv:
                    raise
                time.sleep(0.5)
    except OSError:                 # уже запущено - просто открываем окно
        if "--no-window" not in sys.argv:
            open_window()
        return
    goal_after_restart()
    threading.Thread(target=narrator, daemon=True).start()
    threading.Thread(target=goal_watch, daemon=True).start()
    threading.Thread(target=watch_update, args=(srv, born), daemon=True).start()
    if "--no-window" not in sys.argv:
        threading.Timer(0.5, open_window).start()
    print(f"BS Bot: http://127.0.0.1:{PORT}/")
    srv.serve_forever()
    srv.server_close()
    if srv.restart:
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "--no-window", "--restart"], cwd=ROOT,
                         creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        with open(os.path.join(ROOT, "app_error.txt"), "w", encoding="utf-8") as f:
            f.write(traceback.format_exc())
        raise
