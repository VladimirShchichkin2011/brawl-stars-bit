"""Brawl Stars bot v6.1 (Эль Примо / Шелли, правила + настройки из config.json).

Видит игру через YOLO (models/bs_v1.pt) + цветовую маску ядовитого газа.
Жмёт клавиши BlueStacks: WASD, Space - атака, E - супер, F - гаджет, Q - гиперзаряд.

Что нового в v2:
  * газ: маска по цвету, бот убегает от газа и не идёт к целям в газе;
  * застревание определяется по сдвигу карты (камера следует за бойцом), а не по позиции на экране;
  * враг, совпадающий с собой, отбрасывается;
  * все числа - в config.json, файл перечитывается на лету (его будет править LLM-тактик);
  * status.json (раз в секунду) и matches.jsonl (итог каждого матча) - данные для тактика.

v6.1: победы в паре («Твоя команда лучше всех!») и «Место: 6» читаются; командир работает и с медленными моделями.
v6.0: бот учится. (1) Мозг (brain.py): раз в 3 с выбирает тактику по опыту своих матчей; командир - учитель;
(2) новая тактика hide - спрятаться в кустах и переждать; (3) карта боя буквами для командира (scene.json);
(5) снимок экрана - в отдельном потоке, бот его больше не ждёт (кадров в секунду почти вдвое больше);
(4) незнакомые экраны: командир нажимает сам (hands.py), бот запоминает и дальше справляется без него.
v5.6: стены. (1) Ящик бьём, а его здоровье не падает box_patience секунд - значит, бьём в стену:
перестаём стрелять, обходим ящик и пробуем с другой стороны; 4 стороны не помогли - на 20 с бросаем;
(2) выстрелы не прошли или упёрлись - запоминаем цвет стены на весь матч (obstacles.py: blame).
v5.5: стабильность и скорость. (1) бой подтверждается и при 1-3 кадрах/с (раньше бот стоял, и игра
выкидывала за неактивность); (2) надпись «Осталось ...» OCR читает один раз, дальше она узнаётся по
картинке - OCR в бою больше не занимает процессор; снимок экрана через ADB в бою реже; Windows не
замедляет процесс бота; (3) ошибка захвата экрана (блокировка, сон) не роняет бота: ждёт и в меню
ничего не жмёт; пока бот работает, компьютер не засыпает ("keep_awake"); (4) победы и кубки в
статистике, «ПЕРЕЗАГРУЗИТЬ» после отключения (menus.py); (5) раз в 30 с в лог пишется, на что уходит
время кадра.
v5.4: (0) враг вплотную больше не «пропадает»: раньше всех врагов ближе 3.5% ширины к центру своего
бойца бот считал собой и не бил - теперь собой считается только рамка, почти совпадающая с нашей;
мало здоровья, но враг РЯДОМ (ближе fight_back_range) -> не убегаем, а деремся: бьём и прыгаем
супером (ближнему бойцу от врага не убежать - раньше бот поворачивался спиной и погибал, не атакуя).
Убегаем, только если враги далеко: тогда можно отойти и восстановиться. Выключается "fight_back": false.
v5.3: (1) клавиши жмутся только в ПОДТВЕРЖДЁННОМ бою: кроме своего бойца на экране должна быть
надпись «Осталось бойцов/команд» или таймер матча (OCR в фоне). В командном лобби бойцы тоже стоят
на экране - раньше бот принимал лобби за бой и жал WASD, а раскладка BlueStacks тыкала кнопки меню;
(2) приоритеты в команде: сначала враги, которые бьют союзника, потом ближние; за далёкими врагами
от команды не убегаем; (3) меню (menus.py): «ИГРАТЬ» в лобби - раз в 20 с (в команде лобби остаётся,
пока лидер не запустит - частые нажатия переключали «готов»), «Назад» - только после матча,
незнакомые экраны сохраняются в debug/unknown/ (по ним можно сделать новые кнопки);
в команде с друзьями: видит на кнопке «ГОТОВО» -> один раз жмёт F.
v5.2: следует за союзником (дуо/трио): если врагов нет, держится рядом с ближайшим союзником
(не дальше ally_far), по пути ломает только ящики рядом; союзника не видно - идёт туда, где видел его
последний раз; при отступлении уходит к союзнику. Выключается в config: "follow_ally": false.
v5.1: (1) газ: направление выхода ищется лучами по маске газа (раньше обход стен разворачивал
бойца обратно в газ - пол в газе другого цвета и казался стеной); из газа уходим с запасом и не
идём к целям, путь к которым идёт через газ; (2) у стен держит одну сторону обхода, а к цели,
до которой 4 с не получается дойти, временно не идёт - больше не топчется туда-сюда;
(3) ящик бьёт и при неуверенной детекции (раньше стоял рядом и ждал); (4) отступление - только если
здоровье низкое 0.4 с подряд (одиночная ошибка полоски не считается), а если без видимых врагов
здоровье падает - не стоит, а уходит от места, где последний раз видел врага.
v5: видит преграды (obstacles.py: цвет пола вокруг ног -> маска стен), обходит их по картинке,
не стреляет сквозь стены; дуэль - один враг и у него меньше здоровья, чем у нас -> добиваем, а не бежим;
место в матче читается с экрана итогов (OCR) -> results.jsonl, процент побед - stats.bat.
v4.3: после гибели сам жмёт «Выйти»; снимки для отладки хранятся только за последний матч
(config "debug_shots": "last_match" | "off" | "keep"), старые удаляются автоматически.
v4.2: (1) обход препятствий «вдоль стены» с памятью тупиков вместо случайных рывков;
(2) видит здоровье врагов: добивает раненых, супер - по здоровью цели (добить / не тратить зря).
v4.1: клавиши жмутся ТОЛЬКО в подтверждённом бою (свой боец виден >=60% кадров за 1.5 с
и ADB не видит лобби/итоги/подбор) - раньше WASD на экранах меню нажимали кнопки
раскладки BlueStacks и уводили в Brawl Pass. Меню обрабатываются в фоновом потоке.
v4: играет по кругу сам - в лобби жмёт ИГРАТЬ, после матча ИГРАТЬ СНОВА (menus.py, через ADB).
v3.3: стартует сам (окно BlueStacks выводится на передний план автоматически);
упреждение убрано; отступление только при здоровье <= 40%; к газу можно подходить ближе.
v3: читает свою полоску здоровья; при низком здоровье или резком уроне - не атакует
и уходит от врагов, пока не восстановится. Атакует только подтверждённые цели
(видны 2 кадра подряд), чтобы не бить воздух.

Безопасность: клавиши жмутся только когда окно BlueStacks активно. F8 - пауза, F9 - выход.
"""
import ctypes
import ctypes.wintypes as wt
import json
import math
import os
import random
import re
import subprocess
import sys
import threading
import time

import cv2
import mss
import numpy as np
from ultralytics import YOLO

from live_view import find_bluestacks, client_rect
import brain
from menus import MenuNavigator, make_ocr
from obstacles import ObstacleMap

ROOT = os.environ.get("BS_ROOT") or os.path.dirname(os.path.abspath(__file__))  # общая папка бота (задаёт приложение)
MODEL = os.environ.get("BS_MODEL") or os.path.join(ROOT, "models", "bs_v1.pt")  # модель YOLO (выбирается в приложении)
LOG = os.path.join(ROOT, "bot_log.txt")
CFG_PATH = os.path.join(ROOT, "config.json")
STATUS_PATH = os.path.join(ROOT, "status.json")
MATCHES_PATH = os.path.join(ROOT, "matches.jsonl")

DEFAULT_CFG = {
    "brawler": "el_primo",       # для справки; числа ниже - уже под этого бойца
    "mode": "auto",              # auto | aggressive | defensive | farm  (выбирает тактик)
    "fight_style": "stick",      # stick - держаться вплотную (танк), strafe - кружить на дистанции (Шелли)
    "conf": 0.40,
    "hud_top": 0.13,
    "attack_range": 0.13,        # доли ширины окна
    "chase_factor": 0.6,        # бежим к врагу, пока дальше attack_range*chase_factor
    "retreat_factor": 0.0,      # отступаем, если ближе attack_range*retreat_factor
    "fire_every": 0.25,
    "super_every": 1.0,
    "super_min": 0.13,            # супер жмём, когда враг дальше super_min и ближе super_max (доли ширины)
    "super_max": 0.30,
    "gadget_range": 0.10,
    "gadget_every": 3.0,
    "hyper_every": 3.0,
    "wander_change": 3.5,
    "gas_radius": 0.15,          # газ ближе этого - учитываем при движении
    "gas_danger": 0.07,          # газ ближе этого - бросаем всё и убегаем
    "gas_target_block": 0.06,    # цель, у которой газ ближе этого (или путь к ней через газ), игнорируем
    "gas_exit_margin": 0.04,     # вышли из газа - отходим ещё на столько, только потом снова к целям
    "give_up_time": 4.0,
    "fight_back": True,          # мало здоровья, но враг рядом - деремся, а не убегаем
    "fight_back_range": 0.22,    # «рядом» = ближе этого (доли ширины; не меньше 1.2 дальности атаки)
    "hud_gate": True,            # бой = свой боец + надпись «Осталось ...»/таймер сверху (false - только по бойцу)
    "follow_ally": True,         # держаться рядом с союзником (в соло-режиме союзников нет - ни на что не влияет)
    "ally_near": 0.07,           # ближе к союзнику не подходим (не толкаемся)
    "ally_far": 0.15,            # дальше - догоняем
    "ally_box_range": 0.22,      # ящики дальше этого не ломаем, если отходим от союзника
    "ally_memory": 4.0,          # союзник пропал из кадра - столько секунд идём туда, где его видели         # к цели не удаётся подойти столько секунд - на время её бросаем
    "retreat_confirm": 0.4,      # здоровье должно быть низким столько секунд подряд, чтобы отступить
    "gas_self_excl": 0.06,       # вокруг себя газ не ищем (кольцо под бойцом зелёное)
    "gas_min_blob": 120,         # минимальный размер облака газа (пикс. на картинке 320 px)
    "pickup_time": 2.0,          # сколько секунд идём за кубком после сломанного ящика
    "hp_bar_full": 0.054,        # длина полной полоски здоровья (доли ширины), уточняется в матче
    "hp_retreat": 0.40,          # здоровья меньше - отступаем и не атакуем
    "hp_resume": 0.70,           # отступаем, пока не восстановится до этого
    "hp_burst_drop": 1.01,       # потеряли столько за hp_burst_window секунд - тоже отступаем
    "hp_burst_window": 2.0,
    "retreat_min_time": 2.5,
    "confirm_dist": 0.05,        # цель подтверждена, если и в прошлом кадре рядом была такая же
    "attack_conf": 0.45,
    "super_type": "jump",        # jump - прыжок (Эдгар, Эль Примо), blast - мощный выстрел (Шелли)
    "super_finish_hp": 0.40,     # враг слабее этого - суперим, чтобы добить
    "super_engage_hp": 0.75,     # прыжок в драку - только если у врага не больше этого (и у нас >= 50%)
    "blast_min_hp": 0.30,        # мощный супер не тратим на почти мёртвого - добьём обычной атакой
    "enemy_bar_full": 0.042,     # длина полной полоски врага (доли ширины)
    "low_hp_weight": 0.8,        # насколько охотнее выбираем раненого врага, а не ближайшего
    "debug_shots": "last_match",  # снимки в debug/: last_match - только за последний матч, off - не сохранять, keep - копить
    "auto_menus": True,          # сам жмёт ИГРАТЬ / ИГРАТЬ СНОВА между матчами
    "max_matches": 0,            # остановиться после стольких матчей (0 - без ограничения)
    "stuck_window": 1.0,
    "stuck_min_move": 0.012,
    "self_enemy_dist": 0.035,
    "brain": True,               # учиться на своих матчах и выбирать тактику по опыту
    "brain_control_every": 4,    # каждый такой матч - без мозга, для честного сравнения (0 - никогда)
    "box_patience": 3.0,         # бьём ящик столько секунд, а здоровье не падает -> между нами стена
    "preview_w": 640,
    "preview_fps": 8,            # как часто обновлять окно с картинкой (на игру бота не влияет)
    "keep_awake": True,          # пока бот работает, компьютер не засыпает и экран не гаснет
}
# режим тактика = множители к базовым числам бойца
MODE_MULT = {
    "aggressive": {"chase_factor": 0.8, "retreat_factor": 0.5},
    "defensive": {"chase_factor": 1.2, "retreat_factor": 1.6},
    "farm": {},
    "hide": {"chase_factor": 1.2, "retreat_factor": 1.2},
    "auto": {},
}


class Config:
    def __init__(self):
        self.mtime = 0
        self.raw = dict(DEFAULT_CFG)     # как в файле, без множителей режима
        self.override = None             # режим, который выбрал мозг (None - режим из файла)
        self.data = dict(DEFAULT_CFG)
        if not os.path.exists(CFG_PATH):
            with open(CFG_PATH, "w", encoding="utf-8") as f:
                json.dump(DEFAULT_CFG, f, indent=2, ensure_ascii=False)
        self.reload()

    def reload(self):
        try:
            m = os.path.getmtime(CFG_PATH)
            if m == self.mtime:
                return False
            with open(CFG_PATH, encoding="utf-8") as f:
                new = json.load(f)
            d = dict(DEFAULT_CFG)
            d.update({k: v for k, v in new.items() if k in DEFAULT_CFG})
            self.raw, self.mtime = d, m
            self.use(self.override)
            return True
        except Exception as e:       # битый JSON от тактика не должен ронять бота
            log(f"config.json не прочитан ({e}), оставляю прежние настройки")
            self.mtime = os.path.getmtime(CFG_PATH) if os.path.exists(CFG_PATH) else 0
            return False

    def use(self, mode):
        """Включить режим (None - вернуться к режиму из файла)."""
        self.override = mode
        d = dict(self.raw)
        d["mode"] = mode or d["mode"]
        for k, mul in MODE_MULT.get(d["mode"], {}).items():
            d[k] = d[k] * mul
        self.data = d

    def __getitem__(self, k):
        return self.data[k]


# ---------------- клавиатура (SendInput, скан-коды) ----------------
user32 = ctypes.windll.user32
SC = {"w": 0x11, "a": 0x1E, "s": 0x1F, "d": 0x20, "space": 0x39, "e": 0x12, "f": 0x21, "q": 0x10}
VK_F8, VK_F9 = 0x77, 0x78


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class _U(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _U)]


def _send(scan, up):
    flags = 0x0008 | (0x0002 if up else 0)
    inp = INPUT(type=1, u=_U(ki=KEYBDINPUT(0, scan, flags, 0, None)))
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


class Keys:
    def __init__(self):
        self.held = set()
        self.taps = {"space": 0, "e": 0, "f": 0, "q": 0}

    def set_move(self, keys):
        for k in self.held - keys:
            _send(SC[k], True)
        for k in keys - self.held:
            _send(SC[k], False)
        self.held = set(keys)

    def tap(self, k):
        _send(SC[k], False)
        time.sleep(0.04)
        _send(SC[k], True)
        self.taps[k] += 1

    def release_all(self):
        self.set_move(set())


def clean_debug():
    """Удаляем снимки из debug/ (и debug/menus/) - вызывается при старте и в начале каждого матча."""
    removed = 0
    for sub in ("", "menus"):
        d = os.path.join(ROOT, "debug", sub)
        if not os.path.isdir(d):
            continue
        for f in os.listdir(d):
            if f.lower().endswith(".jpg"):
                try:
                    os.remove(os.path.join(d, f))
                    removed += 1
                except OSError:
                    pass
    return removed


def focus_window(hwnd, rect=None):
    """Выводим BlueStacks на передний план, чтобы не надо было кликать по нему руками."""
    try:
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)                 # SW_RESTORE, если свёрнуто
        kernel32 = ctypes.windll.kernel32
        fg = user32.GetForegroundWindow()
        fg_tid = user32.GetWindowThreadProcessId(fg, None)
        my_tid = kernel32.GetCurrentThreadId()
        user32.AttachThreadInput(fg_tid, my_tid, True)  # «прицепляемся» к активному окну - так Windows разрешает смену фокуса
        user32.keybd_event(0x12, 0, 0, 0)
        user32.keybd_event(0x12, 0, 2, 0)
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        user32.AttachThreadInput(fg_tid, my_tid, False)
        if user32.GetForegroundWindow() != hwnd and rect:
            # запасной вариант: клик по пустой верхней полосе BlueStacks (там нет игровых кнопок)
            user32.SetCursorPos(int(rect["left"] + rect["width"] * 0.5), int(rect["top"] + 8))
            for flag in (0x0002, 0x0004):
                inp = INPUT(type=0, u=_U(mi=MOUSEINPUT(0, 0, 0, flag, 0, None)))
                user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
                time.sleep(0.03)
    except Exception:
        pass
    time.sleep(0.1)
    return user32.GetForegroundWindow() == hwnd


def aim_at(rect, x, y):
    """Ставим курсор на цель внутри окна BlueStacks: прицельный супер летит в сторону курсора."""
    user32.SetCursorPos(int(rect["left"] + x), int(rect["top"] + y))
    time.sleep(0.03)


def pressed_once(vk, state={}):
    down = bool(user32.GetAsyncKeyState(vk) & 0x8000)
    was = state.get(vk, False)
    state[vk] = down
    return down and not was


def log(msg):
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


# ---------------- зрение: газ и движение камеры ----------------
GAS_W = 320


def gas_points(img, hud_top, me_xy=None, me_excl=0.06, min_blob=60):
    """Координаты пикселей газа (в масштабе полного кадра). Газ - светло-мятные облака.
    Мелкие пятна (эффекты, кольцо под бойцом) отбрасываются, круг вокруг себя - тоже."""
    h, w = img.shape[:2]
    gh = int(h * GAS_W / w)
    small = cv2.resize(img, (GAS_W, gh), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    m = cv2.inRange(hsv, (45, 65, 165), (63, 145, 240))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m[: int(gh * hud_top)] = 0
    if me_xy is not None:
        cv2.circle(m, (int(me_xy[0] * GAS_W / w), int(me_xy[1] * GAS_W / w)), int(me_excl * GAS_W), 0, -1)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    keep = np.zeros(n, bool)
    keep[1:] = stats[1:, cv2.CC_STAT_AREA] >= min_blob
    m = np.where(keep[lab], 255, 0).astype(np.uint8)
    ys, xs = np.nonzero(m)
    k = w / GAS_W
    return xs.astype(np.float32) * k, ys.astype(np.float32) * k, m


def gas_ray(gm, w, me, ang, r0, max_d, hud_y):
    """Луч от себя по маске газа: (где начинается газ, сколько идти до чистого места).
    Всё в долях ширины кадра. Край экрана и полоса интерфейса - «не знаем»: ни газ, ни чистое место."""
    H, W = gm.shape
    k = W / w
    c, sn = math.cos(ang), math.sin(ang)
    step = 2.0 / k
    need = 0.03 * w
    r, hit, exit_d, run, run_start = r0 * w, None, None, 0.0, None
    while r <= max_d * w:
        x, y = int((me[0] + c * r) * k), int((me[1] + sn * r) * k)
        if 0 <= x < W and hud_y <= y < H:
            if gm[y, x]:
                if hit is None:
                    hit = r / w
                run, run_start = 0.0, None
            else:
                if run_start is None:
                    run_start = r
                run += step
                if exit_d is None and run >= need:
                    exit_d = (run_start - r0 * w) / w
        r += step
    return (hit if hit is not None else max_d), (exit_d if exit_d is not None else max_d)


def gas_escape(gm, w, me, r0, away, hud_y, steer, om, feet, prev, now):
    """Куда бежать из газа: кратчайший путь до чистого места, подальше от основной массы газа,
    не в известный тупик и не в видимую стену."""
    best, best_c = None, 1e9
    away_ang = math.atan2(away[1], away[0]) if away != (0.0, 0.0) else None
    for i in range(24):
        a = i * math.pi / 12
        hit, ex = gas_ray(gm, w, me, a, r0, 0.35, hud_y)
        c = 3.0 * ex - 1.0 * min(hit, 0.3)
        if away_ang is not None:
            c -= 0.5 * math.cos(a - away_ang)
        if steer._blocked_near(a, w, now):
            c += 3.0                     # тут уже упирались - туда нельзя
        if om.walk is not None and om.free(feet, a, 0.05) < 0.03:
            c += 1.5                     # видимая стена
        if prev is not None and abs((a - prev + math.pi) % (2 * math.pi) - math.pi) < math.radians(30):
            c -= 0.2                     # не дёргаемся между почти равными вариантами
        if c < best_c:
            best, best_c = a, c
    return best


# ---------------- подтверждение боя по надписи сверху ----------------
_CYR = str.maketrans("осталнкмерхвуьбцдОСТАЛНКМЕРХВУЬБЦД", "octanhkmepxbyb6udOCTANHKMEPXBYB6UD")
HUD_LEFT = re.compile(r"(oc?ta[nh]?oc|octa|ta[nh]oc|komah|6oiu|6oui|left)")   # «Осталось бойцов/команд» (OCR путает кириллицу с латиницей)
HUD_TIMER = re.compile(r"^\d[:;.]\d\d$")                                       # таймер матча 2:46


class HudWatcher:
    """В фоне читает верх экрана: в бою там «Осталось бойцов: 7» (шоудаун) или таймер (3 на 3).
    В лобби, на итогах и в подборе этого нет - значит, клавиши там не жмём, даже если YOLO видит бойца."""
    def __init__(self):
        self.ok_t = 0.0
        self.frame = None
        self.engine = None
        self.err = None
        self.kind = None                        # "solo" (бойцов) | "duo" (команд) | "timer" (3 на 3)
        self.tpl = None                         # (маска надписи, ширина кадра) - по ней узнаём бой без OCR
        try:
            self.engine = make_ocr()
        except Exception as e:                  # нет OCR - проверка выключается, работаем как раньше
            self.err = str(e)
            return
        threading.Thread(target=self._loop, daemon=True).start()

    @staticmethod
    def _white(img):
        """Белые буквы надписи (фон карты почти никогда не чисто белый). Масштаб - ширина 960."""
        h, w = img.shape[:2]
        roi = cv2.resize(img[:int(0.16 * h), :int(0.45 * w)], None, fx=960 / w, fy=960 / w,
                         interpolation=cv2.INTER_AREA if w > 960 else cv2.INTER_LINEAR)
        return cv2.inRange(roi, (205, 205, 205), (255, 255, 255))

    def quick(self, img):
        """Та же надпись, что прочитал OCR, на том же месте? (доли миллисекунды)"""
        if self.tpl is None or self.tpl[1] != img.shape[1]:
            return False
        t, _, (x, y) = self.tpl
        m = self._white(img)
        m = m[max(0, y - 4):y + t.shape[0] + 4, max(0, x - 4):x + t.shape[1] + 4]
        if m.shape[0] < t.shape[0] or m.shape[1] < t.shape[1] or not m.any():
            return False
        return float(cv2.matchTemplate(m, t, cv2.TM_CCOEFF_NORMED).max()) > 0.7

    def learn(self, img, box, k):
        """Запоминаем слово «Осталось» (левая часть надписи: число справа меняется)."""
        kk = 960 / img.shape[1] / k                      # из координат OCR в масштаб 960
        x1, y1 = int(min(q[0] for q in box) * kk), int(min(q[1] for q in box) * kk)
        x2, y2 = int(max(q[0] for q in box) * kk), int(max(q[1] for q in box) * kk)
        x2 = x1 + int((x2 - x1) * 0.45)
        t = self._white(img)[max(0, y1):y2, max(0, x1):x2]
        if t.size and t.shape[1] > 40 and 0.12 < (t > 0).mean() < 0.8:
            self.tpl = (t.copy(), img.shape[1], (max(0, x1), max(0, y1)))

    def check(self, img):
        h, w = img.shape[:2]
        k = 960 / w * 1.5
        for name, (x1, x2, y1, y2) in (("left", (0, .45, 0, .16)), ("center", (.35, .65, 0, .13))):
            crop = cv2.resize(img[int(y1 * h):int(y2 * h), int(x1 * w):int(x2 * w)], None, fx=k, fy=k)
            r, _ = self.engine(crop)
            for b, t in ((x[0], x[1]) for x in (r or [])):
                tt = t.translate(_CYR).lower().replace(" ", "")
                if name == "left" and HUD_LEFT.search(tt):
                    self.kind = "duo" if re.search(r"k[o0]m", tt) else "solo"
                    self.learn(img, b, k)
                    return True
                if name == "center" and HUD_TIMER.match(t.strip()):
                    self.kind = "timer"
                    return True
        return False

    def _loop(self):
        while True:
            img, self.frame = self.frame, None
            if img is None:
                time.sleep(0.2)
                continue
            try:
                if self.check(img):
                    self.ok_t = time.time()
            except Exception:
                pass
            time.sleep(0.3)


class Grabber:
    """Снимает экран в отдельном потоке. Снимок занимает ~67 мс - больше, чем всё остальное вместе; раньше бот
    ждал его каждый кадр, теперь снимок делается, пока бот думает, и всегда готов самый свежий."""
    def __init__(self, new_sct):
        self.new_sct, self.rect, self.frame, self.err, self.seq, self.got = new_sct, None, None, None, 0, 0
        self.ms = 0.0
        self.cond = threading.Condition()
        # CAPTUREBLT заставляет Windows ждать перерисовку рабочего стола; для окна игры он не нужен
        for name in ("mss.windows", "mss.windows.gdi"):
            m = sys.modules.get(name)
            if m is not None and hasattr(m, "CAPTUREBLT"):
                m.CAPTUREBLT = 0
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        sct = None
        while True:
            rect = self.rect
            if rect is None:
                time.sleep(0.01)
                continue
            t0 = time.perf_counter()
            try:
                if sct is None:
                    sct = self.new_sct()
                img = np.ascontiguousarray(np.asarray(sct.grab(rect))[:, :, :3])
                if not img[::16, ::16].any():
                    raise RuntimeError("экран чёрный")
                err = None
            except Exception as e:
                img, err = None, e
                try:
                    sct.close()
                except Exception:
                    pass
                sct = None
            self.ms = 0.9 * self.ms + 0.1 * (time.perf_counter() - t0) * 1000
            with self.cond:
                self.frame, self.err, self.seq = img, err, self.seq + 1
                self.cond.notify_all()
            time.sleep(0.5 if err else max(0.002, 0.028 - (time.perf_counter() - t0)))     # не чаще ~35 раз в секунду

    def get(self, rect, timeout=2.0):
        """Самый свежий кадр, которого ещё не видели. Ошибка съёмки - исключение."""
        if rect != self.rect:                     # окно подвинули - старый кадр не годится
            with self.cond:
                self.rect, self.got = dict(rect), self.seq + (1 if self.rect else 0)
        with self.cond:
            if not self.cond.wait_for(lambda: self.seq > self.got, timeout):
                raise RuntimeError("снимок экрана не приходит")
            self.got = self.seq
            if self.err is not None:
                raise self.err
            return self.frame


class Prof:
    """На что уходит время кадра. Раз в 30 с - строка в лог."""
    def __init__(self):
        self.sum, self.n, self.t, self.last_log = {}, 0, 0.0, time.time()
        self.text = ""
        self.grab = None

    def start(self):
        self.t = time.perf_counter()

    def lap(self, name):
        t = time.perf_counter()
        self.sum[name] = self.sum.get(name, 0.0) + t - self.t
        self.t = t

    def frame(self):
        self.n += 1
        if time.time() - self.last_log > 30 and self.n >= 5:
            total = sum(self.sum.values()) / self.n * 1000
            self.text = f"кадр {total:.0f} мс: " + ", ".join(
                f"{k} {v / self.n * 1000:.0f}" for k, v in sorted(self.sum.items(), key=lambda q: -q[1]))
            log("СКОРОСТЬ " + self.text + (f" (снимок в фоне {self.grab():.0f})" if self.grab else ""))
            self.sum, self.n, self.last_log = {}, 0, time.time()


def windows_boost(keep_awake):
    """Windows 11 замедляет фоновые процессы без активного окна - просим этого не делать.
    keep_awake: пока процесс жив, не гасить экран и не засыпать (при выходе бота всё возвращается само)."""
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.GetCurrentProcess.restype = wt.HANDLE
        me = k32.GetCurrentProcess()
        k32.SetPriorityClass.argtypes = [wt.HANDLE, wt.DWORD]
        k32.SetPriorityClass(me, 0x00008000)                       # выше обычного

        class Throttle(ctypes.Structure):
            _fields_ = [("Version", wt.ULONG), ("ControlMask", wt.ULONG), ("StateMask", wt.ULONG)]
        st = Throttle(1, 0x1, 0)                                    # EXECUTION_SPEED: не замедлять
        k32.SetProcessInformation.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD]
        k32.SetProcessInformation(me, 4, ctypes.byref(st), ctypes.sizeof(st))
        if keep_awake:
            k32.SetThreadExecutionState.argtypes = [wt.DWORD]
            k32.SetThreadExecutionState(0x80000000 | 0x1 | 0x2)     # не спать, экран не гасить

        class Power(ctypes.Structure):
            _fields_ = [("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("pct", ctypes.c_ubyte),
                        ("saver", ctypes.c_ubyte), ("left", wt.DWORD), ("full", wt.DWORD)]
        pw = Power()
        if k32.GetSystemPowerStatus(ctypes.byref(pw)) and pw.ac == 0:
            log("Ноутбук работает от батареи - видеокарта и процессор замедлены. Подключи зарядку")
    except Exception as e:
        log(f"Настройка скорости Windows не удалась: {e}")


def battle_gate(battle_ok, me_seen, now, hud_fresh, hud_strict):
    """Мы в бою? me_seen = [(t, виден ли свой боец)]. -> (в бою, боец виден, но надписи боя нет)
    Обычно: боец виден в 60% кадров за 1.5 с (минимум 4 кадра). Если кадров мало (1-3 в секунду) - смотрим
    3 с и хватает двух кадров с бойцом, но надпись «Осталось ...» должна быть прочитана только что."""
    win = [v for t, v in me_seen if now - t < 1.5]
    if len(win) >= 4:
        frac = sum(win) / len(win)
        if not battle_ok and frac >= 0.6:
            return (True, False) if hud_fresh else (False, True)
        return battle_ok and frac >= 0.2, False
    win = [v for t, v in me_seen if now - t < 3.0]
    if len(win) < 3:
        return battle_ok, False
    if not battle_ok and sum(win) >= 2:
        return (True, False) if hud_strict else (False, not hud_fresh)
    return battle_ok and sum(win) > 0, False


def ang_diff(a, b):
    return abs((a - b + math.pi) % (2 * math.pi) - math.pi)


class BoxGuard:
    """Следит, падает ли здоровье ящика, пока мы его бьём. Не падает - между нами стена, меняем сторону.
    Ящики помним в координатах карты 60 с вместе со сторонами, с которых они не пробиваются."""
    MAX_TRIES = 4

    def __init__(self):
        self.items = []
        self.cur = None

    def shift(self, dx, dy):
        for it in self.items:
            it["x"] += dx
            it["y"] += dy

    def pick(self, x, y, w, now):
        """Запись про этот ящик (новая, если такого ещё не видели)."""
        self.items = [i for i in self.items if now - i["t"] < 60]
        it = min(self.items, key=lambda i: math.hypot(i["x"] - x, i["y"] - y), default=None)
        if it is None or math.hypot(it["x"] - x, it["y"] - y) / w > 0.05:
            it = {"bad": [], "tries": 0, "goal": None, "until": 0.0, "fire": 0.0, "ref": None, "hp": [], "good": False}
            self.items.append(it)
        it["x"], it["y"], it["t"] = x, y, now
        if it is not self.cur:
            it["fire"], it["hp"], it["ref"] = 0.0, [], None
            self.cur = it
        return it

    @staticmethod
    def feed(it, ratio, firing, dt, patience):
        """ratio - длина полоски (None - не видно). True - стреляем впустую."""
        if ratio is not None:
            it["hp"] = (it["hp"] + [ratio])[-3:]
            if len(it["hp"]) == 3:
                m = sorted(it["hp"])[1]
                if it["ref"] is None or m > it["ref"]:
                    it["ref"] = m
                elif m < it["ref"] * 0.88:            # здоровье упало - попадаем
                    it["ref"], it["fire"], it["good"] = m, 0.0, True
        if firing:
            it["fire"] += dt
        # полоску не видно (закрыта, вспышки) - ждём дольше: живой ящик под огнём столько не держится
        return it["fire"] > (patience if it["ref"] is not None else max(8.0, 2 * patience))

    def flank(self, it, me, w, radius, now, bad_point, cost_point):
        """Не пробивается отсюда: выбираем точку с другой стороны ящика. False - стороны кончились."""
        it["bad"].append(math.atan2(me[1] - it["y"], me[0] - it["x"]))
        it["tries"] += 1
        it["fire"], it["hp"], it["ref"], it["goal"] = 0.0, [], None, None
        if it["tries"] > self.MAX_TRIES:
            return False
        here, best, best_c = it["bad"][-1], None, 1e9
        for k in range(16):
            a = k * math.pi / 8
            if min(ang_diff(a, b) for b in it["bad"]) < math.radians(50):
                continue
            x, y = it["x"] + math.cos(a) * radius * w, it["y"] + math.sin(a) * radius * w
            if bad_point(x, y):
                continue
            c = ang_diff(a, here) / math.pi + cost_point(x, y, it["x"], it["y"])
            if c < best_c:
                best, best_c = a, c
        if best is None:
            return False
        it["goal"], it["until"] = best, now + 4.0
        return True

    @staticmethod
    def flank_step(it, me, w, radius, now):
        """Куда идти, чтобы сменить сторону. None - пришли (или не смогли), можно снова стрелять."""
        if it["goal"] is None:
            return None
        x, y = it["x"] + math.cos(it["goal"]) * radius * w, it["y"] + math.sin(it["goal"]) * radius * w
        d = math.hypot(x - me[0], y - me[1]) / w
        if d < 0.025:
            it["goal"] = None
            return None
        if now > it["until"]:                         # не дошли за 4 с - с той стороны не подойти
            it["bad"].append(it["goal"])
            it["goal"] = None
            return None
        # идём по дуге вокруг ящика, а не сквозь него
        a_me = math.atan2(me[1] - it["y"], me[0] - it["x"])
        turn = (it["goal"] - a_me + math.pi) % (2 * math.pi) - math.pi
        if abs(turn) > math.radians(50):
            a = a_me + math.copysign(math.radians(45), turn)
            r = radius * 1.15
            x, y = it["x"] + math.cos(a) * r * w, it["y"] + math.sin(a) * r * w
        return x, y


class CameraMotion:
    """Сдвиг карты между кадрами (phase correlation). Камера держит бойца в центре,
    поэтому реальное движение бойца ~ сдвиг карты + сдвиг бойца на экране."""
    def __init__(self):
        self.prev = None
        self.win = None

    def update(self, img, hud_top):
        h, w = img.shape[:2]
        g = cv2.cvtColor(img[int(h * hud_top):], cv2.COLOR_BGR2GRAY)
        g = cv2.resize(g, (320, int(g.shape[0] * 320 / w))).astype(np.float32)
        if self.win is None or self.win.shape != g.shape:
            self.win = cv2.createHanningWindow((g.shape[1], g.shape[0]), cv2.CV_32F)
            self.prev = None
        shift = None                       # None = сдвиг не удалось надёжно измерить
        if self.prev is not None:
            (sx, sy), resp = cv2.phaseCorrelate(self.prev, g, self.win)
            if resp > 0.05:
                shift = (sx * w / 320, sy * w / 320)
        self.prev = g
        return shift


def my_hp_bar(img, box, color="green"):
    """Зелёная полоска здоровья над своим бойцом -> (длина_пикс, (x, y)) или None.
    Полоска: несколько строк подряд, где самый длинный зелёный отрезок начинается в одной точке
    (левый край полоски чуть левее центра бойца) и почти одной длины. Ник так ровно не выстраивается."""
    h, w = img.shape[:2]
    x1, y1, x2, y2 = box
    cx, bh = (x1 + x2) / 2, y2 - y1
    rx1, rx2 = int(max(0, cx - 0.07 * w)), int(min(w, cx + 0.07 * w))
    ry1, ry2 = int(max(0, y1 - 0.05 * h)), int(min(h, y1 + 0.6 * bh))
    roi = img[ry1:ry2, rx1:rx2]
    if roi.size == 0:
        return None
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    if color == "green":
        g = cv2.inRange(hsv, (24, 110, 130), (80, 255, 255)) > 0
    else:                                   # красная полоска врага
        g = (cv2.inRange(hsv, (0, 130, 130), (7, 255, 255)) > 0) | (cv2.inRange(hsv, (172, 130, 130), (180, 255, 255)) > 0)
    g = g.astype(np.int8)
    d = np.diff(np.pad(g, ((0, 0), (1, 1))), axis=1)
    runs = []
    for r in range(g.shape[0]):
        st, en = np.nonzero(d[r] == 1)[0], np.nonzero(d[r] == -1)[0]
        if len(st):
            L = en - st
            i = int(L.argmax())
            runs.append((int(st[i]) + rx1, int(L[i])))
        else:
            runs.append((0, 0))
    min_rows = max(3, int(0.005 * h))
    left_lo, left_hi = cx - 0.05 * w, cx - 0.005 * w
    groups, cur = [], []
    for r, (s, L) in enumerate(runs):
        ok = 0.004 * w <= L <= 0.07 * w and left_lo <= s <= left_hi
        if ok and cur and abs(s - cur[-1][1]) <= 3 and abs(L - cur[-1][2]) <= max(3, 0.15 * L):
            cur.append((r, s, L))
        else:
            if len(cur) >= min_rows:
                groups.append(cur)
            cur = [(r, s, L)] if ok else []
    if len(cur) >= min_rows:
        groups.append(cur)
    if not groups:
        return None
    gb = max(groups, key=lambda g: len(g) * np.median([x[2] for x in g]))
    L = int(np.median([x[2] for x in gb]))
    return L, (gb[0][1], ry1 + gb[len(gb) // 2][0])


class Steer:
    """Обход препятствий «вдоль стены» (bug-алгоритм).
    Упёрлись -> выбираем сторону обхода и держим её (никаких рывков туда-сюда), с каждым новым
    упором отклоняемся сильнее; раз в ~0.8 с пробуем повернуть обратно к цели - так огибаем угол.
    Тупики запоминаются в координатах карты (одометрия по сдвигу камеры), чтобы не лезть туда снова."""
    def __init__(self):
        self.side = 0
        self.offset = 0.0
        self.last_change = 0.0
        self.last_relax = 0.0
        self.goal = None
        self.pref_side = random.choice([1, -1])
        self.pos = [0.0, 0.0]
        self.blocked = []          # (t, x, y, угол)

    def odometry(self, cdx, cdy, me_dx, me_dy):
        self.pos[0] += me_dx - cdx
        self.pos[1] += me_dy - cdy

    def _blocked_near(self, ang, w, now):
        for t, x, y, a in self.blocked:
            if now - t < 20 and math.hypot(x - self.pos[0], y - self.pos[1]) / w < 0.05 \
                    and abs((ang - a + math.pi) % (2 * math.pi) - math.pi) < math.radians(35):
                return True
        return False

    def on_stuck(self, ang, w, now):
        if self.goal is None:
            self.goal = ang
        self.blocked = [b for b in self.blocked if now - b[0] < 20][-40:] + [(now, self.pos[0], self.pos[1], ang)]
        if self.side == 0:
            # сторона, куда меньше известных тупиков; при равенстве - та, что выручила в прошлый раз
            free = {s: sum(not self._blocked_near(self.goal + s * math.radians(o), w, now) for o in (60, 90, 120))
                    for s in (1, -1)}
            self.side = self.pref_side if free[1] == free[-1] else max(free, key=free.get)
            self.offset = math.radians(70)
        else:
            self.offset += math.radians(35)
            if self.offset > math.radians(165):          # с этой стороны не обойти - пробуем другую
                self.side, self.offset = -self.side, math.radians(70)
        self.last_change = self.last_relax = now

    def heading(self, goal_ang, w, now):
        if self.goal is None or abs((goal_ang - self.goal + math.pi) % (2 * math.pi) - math.pi) > math.radians(60):
            if self.side:                                # цель сменилась - обход заново
                self.side, self.offset = 0, 0.0
        self.goal = goal_ang
        if self.side and now - self.last_change > 1.0 and now - self.last_relax > 0.8:
            self.offset -= math.radians(30)              # пробуем повернуть обратно к цели
            self.last_relax = now
            if self.offset <= 0:
                self.pref_side, self.side, self.offset = self.side, 0, 0.0   # обошли
        ang = goal_ang + self.side * self.offset
        turn = self.side or self.pref_side
        for _ in range(4):                               # известный тупик рядом - доворачиваем
            if not self._blocked_near(ang, w, now):
                break
            ang += turn * math.radians(35)
        return ang


def move_keys(dx, dy):
    n = math.hypot(dx, dy)
    if n < 1e-6:
        return set()
    dx, dy = dx / n, dy / n
    k = set()
    if dx > 0.38: k.add("d")
    if dx < -0.38: k.add("a")
    if dy > 0.38: k.add("s")
    if dy < -0.38: k.add("w")
    return k


def iou(a, b):
    """Перекрытие двух рамок (x1, y1, x2, y2): 0 - не касаются, 1 - совпадают."""
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def center(d):
    return (d[2] + d[4]) / 2, (d[3] + d[5]) / 2


def norm(v):
    n = math.hypot(*v)
    return (v[0] / n, v[1] / n) if n > 1e-6 else (0.0, 0.0)


def main():
    open(LOG, "w").close()
    cfg = Config()
    hwnd, title = find_bluestacks()
    if hwnd is None:
        log("Не нашёл окно BlueStacks")
        return
    log(f"Версия {__doc__.split('(')[0].split('bot')[-1].strip()}, окно: {title}. Бот стартует сам. F8 - пауза, F9 - выход. Режим: {cfg['mode']}")

    windows_boost(cfg["keep_awake"])
    try:
        import torch
        torch.set_num_threads(2)             # считает видеокарта, лишние потоки только мешают эмулятору
    except Exception:
        pass
    model = YOLO(MODEL)
    names = model.names
    new_sct = lambda: mss.MSS() if hasattr(mss, "MSS") else mss.mss()
    eyes = Grabber(new_sct)
    prof = Prof()
    prof.grab = lambda: eyes.ms
    last_frame_t = time.time()               # когда последний раз получили картинку экрана
    guard = BoxGuard()                       # бьём ящик или стену перед ним?
    trail = []                               # [x, y, t] - где мы недавно шли (на экране): там точно пол
    grab_fail = None                         # с какого момента экран не снимается
    keys = Keys()
    cam = CameraMotion()
    cv2.namedWindow("bot", cv2.WINDOW_NORMAL)
    cv2.moveWindow("bot", 0, 0)
    cv2.imshow("bot", np.zeros((90, 640, 3), np.uint8))
    cv2.waitKey(1)
    time.sleep(0.3)
    log("BlueStacks на переднем плане" if focus_window(hwnd, client_rect(hwnd)) else
        "Не удалось вывести BlueStacks вперёд - кликни по нему один раз")
    focus_tries = 0
    if cfg["debug_shots"] != "keep":
        n = clean_debug()
        if n:
            log(f"Удалил старые снимки отладки: {n} шт.")
    nav = MenuNavigator(log) if cfg["auto_menus"] else None
    if nav:
        nav.save_shots = cfg["debug_shots"] != "off"
        nav.brawler_fn = lambda: cfg["brawler"]

        def press_ready():
            """Командное лобби: F в раскладке BlueStacks нажимает «ГОТОВО». Только если BlueStacks впереди."""
            if user32.GetForegroundWindow() != hwnd:
                focus_window(hwnd, client_rect(hwnd))
            if user32.GetForegroundWindow() != hwnd:
                return False
            keys.tap("f")
            return True
        nav.ready_fn = press_ready
    last_any_det = time.time()
    matches_done = 0
    me_seen = []             # (t, виден ли свой боец)
    battle_ok = False
    battle_lost_since = time.time()
    hudw = HudWatcher() if cfg["hud_gate"] else None
    if hudw and hudw.engine is None:
        log(f"Нет OCR ({hudw.err}) - бой определяю только по своему бойцу")
        hudw = None
    last_hud_feed = 0.0
    last_hud_warn = 0.0
    if nav:
        nav.kind_fn = lambda: hudw.kind if hudw else None
        nav.battle_slow_fn = lambda: (hudw is not None and time.time() - hudw.ok_t < 1.5
                                      and time.time() - last.get("me_t", 0) < 1.0)

    paused = False
    last = {"fire": 0, "super": 0, "gadget": 0, "hyper": 0, "status": 0, "wander": 0, "cfg": 0}
    wander_dir = (1.0, 0.0)
    steer = Steer()
    om = ObstacleMap()
    prev_me = None
    enemy_tracks = []        # [x, y, t, [(t, hp)]] - здоровье врагов, сглаженное по кадрам
    motion = []              # (t, cam_dx, cam_dy, me_x, me_y, moving)
    no_me_since = None
    box_track = None         # [x, y, t] - последний ящик, который ломали
    pickup = None            # [x, y, until] - туда выпал кубок силы
    hp_hist = []             # (t, доля здоровья)
    hp_full = None
    retreat_until = 0
    low_hp_since = None      # с какого момента здоровье ниже порога отступления
    escaping = False         # уходим из газа (с запасом, а не до самой границы)
    escape_ang = None
    escape_hold = None       # [угол, до_когда, сторона] - упёрлись при бегстве из газа: идём вдоль стены
    ignore = []              # [x, y, до_когда] - цели, к которым не смогли подойти
    prog = None              # [x, y, лучшее_расстояние, когда_было, [(t, x, y) где были]] - продвигаемся ли к цели
    last_enemy = None        # [x, y, t] - где последний раз видели врага
    ally_track = None        # [x, y, t] - где последний раз видели союзника
    prev_allies = []
    last_act = time.time()   # когда последний раз что-то делали (двигались / жали кнопки)
    prev_enemies, prev_boxes = [], []
    match = None             # статистика текущего матча
    mind = None              # brain.Brain - выбирает тактику по опыту
    think_t = 0.0            # когда думали последний раз
    bush_goal = None         # куда бежим прятаться
    advice = {}              # подсказка командира (advice.json)
    frames, t_fps, fps = 0, time.time(), 0.0

    if nav:
        nav.battle_fn = lambda: battle_ok
        nav.run_forever(lambda: (not paused and not battle_ok and time.time() - battle_lost_since > 2.5
                                 and time.time() - last_frame_t < 5       # экран не виден - играть не сможем
                                 and not (cfg["max_matches"] and matches_done >= cfg["max_matches"])))

    while True:
        if pressed_once(VK_F9):
            log("F9 - выход")
            break
        if pressed_once(VK_F8):
            paused = not paused
            log("ПАУЗА" if paused else "ПРОДОЛЖАЮ")
        now = time.time()
        if now - last["cfg"] > 1.0:
            last["cfg"] = now
            if cfg.reload() and cfg.mtime:
                log(f"config.json перечитан, режим: {cfg['mode']}")

        rect = client_rect(hwnd)
        if rect["width"] < 100:
            keys.release_all()
            time.sleep(0.2)
            continue
        prof.lap("прочее") if prof.t else prof.start()
        try:
            img = eyes.get(rect)
        except Exception as e:               # экран заблокирован, гаснет, сон - ждём, а не падаем
            keys.release_all()
            if grab_fail is None:
                grab_fail = now
                battle_ok = False
                log(f"Не вижу экран ({str(e)[:80]}). Жду: разблокируй компьютер, бот продолжит сам")
            time.sleep(1.0)
            continue
        if grab_fail is not None:
            log(f"Экран снова видно (не было {now - grab_fail:.0f} с) - продолжаю")
            grab_fail = None
            prog, motion, cam.prev = None, [], None      # пауза - не «топтание на месте»
            focus_window(hwnd, rect)
        last_frame_t = now
        prof.lap("ждал кадр")
        h, w = img.shape[:2]
        hud = cfg["hud_top"]
        cam_shift = cam.update(img, hud)          # сдвиг карты с прошлого кадра (или None)
        cam_ok = cam_shift is not None
        cdx, cdy = cam_shift if cam_ok else (0.0, 0.0)
        prof.lap("камера")
        r = model.predict(img, imgsz=960, conf=cfg["conf"], device=0, verbose=False)[0]
        found = list(zip(r.boxes.xyxy.cpu().numpy(), r.boxes.cls.cpu().numpy(), r.boxes.conf.cpu().numpy()))
        prof.lap("нейросеть")

        dets = []
        for b, c, s in found:
            x1, y1, x2, y2 = map(float, b)
            if (y1 + y2) / 2 < hud * h:
                continue
            dets.append((names[int(c)], float(s), x1, y1, x2, y2))

        mes = sorted([d for d in dets if d[0] == "me"], key=lambda d: -d[1])
        enemies = [d for d in dets if d[0] == "enemy"]
        boxes = [d for d in dets if d[0] == "box"]
        allies = [d for d in dets if d[0] == "ally"]

        # --- кто я ---
        fallback = (w / 2, h * 0.55)        # камера держит бойца примерно тут
        if mes:
            mx, my = center(mes[0])
            no_me_since = None
        else:
            # «враг» прямо в точке, где должен быть я, - скорее всего это я
            near_c = [d for d in enemies if math.hypot(center(d)[0] - fallback[0], center(d)[1] - fallback[1]) / w < 0.06]
            if near_c:
                mx, my = center(near_c[0])
                enemies = [d for d in enemies if d is not near_c[0]]
                no_me_since = None
            else:
                mx, my = fallback
                no_me_since = no_me_since or now
        if mes:
            # «враг» - это мы сами, только если его рамка почти совпадает с нашей. Раньше отбрасывали всех
            # ближе self_enemy_dist по центру - и враг вплотную (ближний бой!) пропадал, бот его не бил
            enemies = [d for d in enemies if iou(d[2:6], mes[0][2:6]) < 0.7
                       and math.hypot(center(d)[0] - mx, center(d)[1] - my) / w > 0.012]
        else:
            enemies = [d for d in enemies if math.hypot(center(d)[0] - mx, center(d)[1] - my) / w > cfg["self_enemy_dist"]]

        # --- подтверждение целей: была рядом в прошлом кадре (с учётом сдвига карты) ---
        def confirmed(d, prev, min_conf):
            x, y = center(d)
            return d[1] >= min_conf and any(
                math.hypot(x - (px + cdx), y - (py + cdy)) / w < cfg["confirm_dist"] for px, py in prev)
        enemies_conf = [d for d in enemies if confirmed(d, prev_enemies, cfg["attack_conf"])]
        # ящик не стреляет в ответ: бьём при любой уверенности модели (когда стоим на ящике, он
        # частично закрыт нами и уверенность падает - раньше из-за этого стояли рядом и ждали)
        boxes_conf = [d for d in boxes if confirmed(d, prev_boxes, cfg["conf"])]
        allies = [d for d in allies if math.hypot(center(d)[0] - mx, center(d)[1] - my) / w > cfg["self_enemy_dist"]]
        allies_conf = [d for d in allies if confirmed(d, prev_allies, cfg["attack_conf"])]
        prev_enemies = [center(d) for d in enemies]
        prev_boxes = [center(d) for d in boxes]
        prev_allies = [center(d) for d in allies]

        # --- своё здоровье по полоске (медиана за 0.6 с - вспышки и эффекты не мешают) ---
        hp = None
        if mes:
            bar = my_hp_bar(img, mes[0][2:6])
            if bar and bar[0] / w <= 0.07:
                L = bar[0] / w
                hp_full = max(hp_full or cfg["hp_bar_full"], min(L, 0.065)) if L > 0.045 else (hp_full or cfg["hp_bar_full"])
                hp_hist.append((now, min(1.0, L / hp_full)))
        hp_hist = [p_ for p_ in hp_hist if now - p_[0] < max(cfg["hp_burst_window"], 0.6) + 0.5]
        recent = [v for t_, v in hp_hist if now - t_ < 0.6]
        if len(recent) >= 2:
            hp = float(np.median(recent))
            # резкий урон: сравниваем медианы (было 2 с назад vs сейчас), одиночные выбросы не считаются
            old = [v for t_, v in hp_hist if cfg["hp_burst_window"] - 0.6 < now - t_ <= cfg["hp_burst_window"]]
            burst = len(old) >= 2 and float(np.median(old)) - hp >= cfg["hp_burst_drop"]
            if hp <= cfg["hp_retreat"]:
                low_hp_since = low_hp_since or now
            else:
                low_hp_since = None
            low_ok = low_hp_since is not None and now - low_hp_since >= cfg["retreat_confirm"]
            if low_ok or burst:
                if now > retreat_until and match:
                    match["retreats"] += 1
                retreat_until = max(retreat_until, now + cfg["retreat_min_time"])
            elif now < retreat_until and hp < cfg["hp_resume"]:
                retreat_until = max(retreat_until, now + 0.5)   # продлеваем, пока не восстановимся
            elif now < retreat_until and hp >= cfg["hp_resume"] and retreat_until - now < cfg["retreat_min_time"] - 1.0:
                retreat_until = now                              # восстановились - снова в бой
        retreating = now < retreat_until

        # --- одометрия: где мы на карте ---
        if mes and prev_me is not None:
            steer.odometry(cdx, cdy, mx - prev_me[0], my - prev_me[1])
        elif cam_ok:
            steer.odometry(cdx, cdy, 0.0, 0.0)
        prev_me = (mx, my) if mes else None

        # --- здоровье врагов (полоска над головой, медиана за 0.5 с по каждому врагу) ---
        new_tracks = []
        for d in enemies:
            ex, ey = center(d)
            tr = None
            for t_ in enemy_tracks:
                if math.hypot(ex - (t_[0] + cdx), ey - (t_[1] + cdy)) / w < 0.06:
                    tr = t_
                    break
            if tr is None:
                tr = [ex, ey, now, []]
            else:
                enemy_tracks.remove(tr)
                tr[0], tr[1], tr[2] = ex, ey, now
            bar = my_hp_bar(img, d[2:6], "red")
            if bar and bar[0] / w <= 0.06:
                tr[3].append((now, min(1.0, bar[0] / w / cfg["enemy_bar_full"])))
            tr[3] = [v for v in tr[3] if now - v[0] < 0.5]
            new_tracks.append(tr)
        enemy_tracks = new_tracks

        def enemy_hp(d):
            ex, ey = center(d)
            for t_ in enemy_tracks:
                if abs(t_[0] - ex) < 1 and abs(t_[1] - ey) < 1 and t_[3]:
                    return float(np.median([v for _, v in t_[3]]))
            return None

        # --- дуэль: враг один и у него меньше здоровья, чем у нас -> не бежим, добиваем ---
        duel = False
        fight_back = False
        fb_hold = now < last.get("fight_back_until", 0)   # начали отбиваться - не бросаем драку из-за мигания врага
        if retreating and len(enemies) == 1 and hp is not None:
            e1 = enemy_hp(enemies[0])
            if e1 is not None and e1 < hp:
                retreating, duel = False, True
        # --- мало здоровья, но враг вплотную: убегать поздно (догонит и добьёт в спину) - деремся ---
        if retreating and cfg["fight_back"]:
            fb_range = max(cfg["fight_back_range"], cfg["attack_range"] * 1.2)
            if enemies and min(math.hypot(center(d)[0] - mx, center(d)[1] - my) for d in enemies) / w < fb_range:
                retreating, fight_back = False, True
                last["fight_back_until"] = now + 1.5
            elif fb_hold:
                retreating, fight_back = False, True

        # --- преграды: где пол, где стены (по цвету пола вокруг ног) ---
        if mes:
            feet = (mx, mes[0][5] - 0.15 * (mes[0][5] - mes[0][3]))
        else:
            feet = (mx, my)
        # --- газ ---
        gx, gy, gmask = gas_points(img, hud, (mx, my), cfg["gas_self_excl"], cfg["gas_min_blob"])
        gas_hud_y = int(gmask.shape[0] * hud)
        gas_r0 = cfg["gas_self_excl"] + 0.005
        gas_min, gas_push, gas_away = 9.9, (0.0, 0.0), (0.0, 0.0)
        if len(gx):
            dx, dy = mx - gx, my - gy
            dist = np.hypot(dx, dy) / w
            gas_min = float(dist.min())
            near = dist < cfg["gas_radius"]
            if near.any():
                wgt = 1.0 / np.maximum(dist[near], 0.02) ** 2
                gas_push = norm((float((dx[near] / (dist[near] * w) * wgt).sum()),
                                 float((dy[near] / (dist[near] * w) * wgt).sum())))
            far = dist < 0.5                          # куда в целом отступает газ (вся масса)
            if far.any():
                wgt = 1.0 / np.maximum(dist[far], 0.02)
                gas_away = norm((float((dx[far] / (dist[far] * w) * wgt).sum()),
                                 float((dy[far] / (dist[far] * w) * wgt).sum())))

        for tr_ in trail:
            tr_[0] += cdx; tr_[1] += cdy
        trail = [tr_ for tr_ in trail if now - tr_[2] < 6.0][-60:]
        if mes and (not trail or math.hypot(feet[0] - trail[-1][0], feet[1] - trail[-1][1]) / w > 0.01):
            trail.append([feet[0], feet[1], now])
        guard.shift(cdx, cdy)
        om.update(img, feet, [d[2:6] for d in dets], now, hud, gmask, [(t_[0], t_[1]) for t_ in trail])

        def in_gas(x, y):
            """Цель в газе или у самого газа, либо дорога к ней идёт через газ."""
            if not len(gx):
                return False
            if float((np.hypot(gx - x, gy - y) / w).min()) < cfg["gas_target_block"]:
                return True
            d_ = math.hypot(x - mx, y - my) / w
            if d_ <= gas_r0:
                return False
            hit, _ = gas_ray(gmask, w, (mx, my), math.atan2(y - my, x - mx), gas_r0, d_, gas_hud_y)
            return hit < d_

        # точки на карте сдвигаются вместе с картой
        for ig in ignore:
            ig[0] += cdx; ig[1] += cdy
        ignore = [ig for ig in ignore if now < ig[2]]
        if prog:
            prog[0] += cdx; prog[1] += cdy
        if last_enemy:
            last_enemy[0] += cdx; last_enemy[1] += cdy
        if ally_track:
            ally_track[0] += cdx; ally_track[1] += cdy
        if allies_conf:
            na = min(allies_conf, key=lambda d: math.hypot(center(d)[0] - mx, center(d)[1] - my))
            ally_track = [*center(na), now]
        elif ally_track and now - ally_track[2] > cfg["ally_memory"]:
            ally_track = None
        if enemies:
            ne = min(enemies, key=lambda d: math.hypot(center(d)[0] - mx, center(d)[1] - my))
            last_enemy = [*center(ne), now]

        def ignored(d):
            x, y = center(d)
            return any(math.hypot(x - ig[0], y - ig[1]) / w < 0.07 for ig in ignore)

        enemies_ok = [d for d in enemies if not in_gas(*center(d)) and not ignored(d)]
        boxes_ok = [d for d in boxes if not in_gas(*center(d)) and not ignored(d)]

        # окно предпросмотра «bot» иногда забирает фокус себе - возвращаем его BlueStacks
        fg = user32.GetForegroundWindow()
        if fg != hwnd and focus_tries < 5:
            buf = ctypes.create_unicode_buffer(64)
            user32.GetWindowTextW(fg, buf, 64)
            if buf.value == "bot":
                focus_tries += 1
                focus_window(hwnd)

        if dets:
            last_any_det = now
        # --- строгая проверка «мы в бою»: свой боец виден стабильно и это точно не меню ---
        me_seen.append((now, bool(mes)))
        me_seen = [p_ for p_ in me_seen if now - p_[0] < 3.0]
        menu_now = bool(nav) and nav.menu_now()
        # надпись боя: сначала быстрая проверка по картинке, OCR - только если она не узнала
        if hudw and hudw.quick(img):
            hudw.ok_t = now
        elif hudw and mes and now - last_hud_feed > (0.8 if not battle_ok else 3.0) and now - hudw.ok_t > 2.5:
            hudw.frame = img
            last_hud_feed = now
        hud_fresh = hudw is None or now - hudw.ok_t < (4.0 if hudw.tpl else 8.0)
        hud_alive = hudw is None or now - hudw.ok_t < 20.0
        if menu_now or not hud_alive:
            battle_ok = False
        else:
            battle_ok, no_hud = battle_gate(battle_ok, me_seen, now, hud_fresh, hudw is None or now - hudw.ok_t < 5.0)
            if no_hud and now - last_hud_warn > 30:
                last_hud_warn = now
                log("Вижу бойца, но сверху нет «Осталось ...»/таймера - это лобби или меню, клавиши не жму")
        if battle_ok:
            battle_lost_since = now
        in_battle = battle_ok
        nav_allow = now - last_any_det > 12
        if nav:
            nav.allow_back = nav_allow
            if cfg["max_matches"] and matches_done >= cfg["max_matches"] and not last.get("limit_logged"):
                log(f"Сыграно {matches_done} матчей - лимит max_matches, в новые не захожу")
                last["limit_logged"] = 1
            # бой вот-вот начнётся - клавиатуре нужен фокус на BlueStacks
            if (nav.screen == "matchmaking" and user32.GetForegroundWindow() != hwnd
                    and now - last.get("focus", 0) > 5):
                last["focus"] = now
                focus_window(hwnd, rect)
        if mes:
            last["me_t"] = now
        # своего бойца нет в кадре дольше 0.3 с - клавиши не жмём вообще (это может быть уже экран итогов).
        # При 2-4 кадрах/с один пропущенный кадр - это уже 0.3-0.5 с, поэтому ждём полтора кадра (до 0.8 с)
        active = (user32.GetForegroundWindow() == hwnd and not paused and in_battle
                  and now - last.get("me_t", 0) < max(0.3, min(0.8, 1.6 / max(fps, 0.5))))

        # надпись «Осталось ...» пропала с экрана - бой кончился, клавиши отпускаем сразу
        if hudw and hudw.tpl and hudw.kind in ("solo", "duo") and now - hudw.ok_t > 1.5 + 1.6 / max(fps, 1):
            active = False

        # --- учёт матча ---
        if in_battle and match is None:
            match = {"start": now, "gas_time": 0.0, "fight_time": 0.0, "stuck": 0, "retreats": 0, "hp_min": 1.0,
                     "taps0": dict(keys.taps), "mode": cfg["mode"], "max_enemies": 0}
            om.reset()                       # новая карта: пол и ящики учим заново
            guard, trail = BoxGuard(), []
            bush_goal, think_t, advice = None, 0.0, {}
            if hudw:
                hudw.tpl = None                 # перечитать надпись: «бойцов» (один) или «команд» (пара) - режим мог смениться
            cfg.use(None)
            mind = None
            if cfg["brain"]:
                base = cfg["mode"] if cfg["mode"] in brain.ACTIONS else "auto"
                mind = brain.Brain(cfg["brawler"], base, control_every=cfg["brain_control_every"], log=log)
                mind.begin(now)
            log(f"--- матч начался --- (боец в настройках: {cfg['brawler']}; другой боец - запусти brawler.bat)")
            if cfg["debug_shots"] == "last_match":
                clean_debug()                    # храним снимки только последнего матча
        if match is not None and not in_battle and now - battle_lost_since > 8:
            res = {"end": time.strftime("%Y-%m-%d %H:%M:%S"), "duration": round(now - match["start"], 1),
                   "time_in_gas_danger": round(match["gas_time"], 1), "fight_time": round(match["fight_time"], 1),
                   "stuck_events": match["stuck"], "max_enemies_seen": match["max_enemies"], "mode": match["mode"],
                   "shots": keys.taps["space"] - match["taps0"]["space"],
                   "supers": keys.taps["e"] - match["taps0"]["e"],
                   "retreats": match["retreats"], "hp_min": round(match["hp_min"], 2)}
            with open(MATCHES_PATH, "a", encoding="utf-8") as f:
                f.write(json.dumps(res, ensure_ascii=False) + "\n")
            log(f"--- матч закончился: {res}")
            matches_done += 1
            if mind:
                ep = mind.end(battle_lost_since, {"duration": res["duration"], "hp_min": res["hp_min"]})
                cfg.use(None)
                if ep:                          # учимся в отдельном процессе, чтобы не тормозить игру
                    try:
                        subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "brain.py"),
                                          "train", cfg["brawler"]], env=dict(os.environ, BS_ROOT=ROOT),
                                         creationflags=0x08000000 | 0x00004000 if os.name == "nt" else 0)
                    except OSError as e:
                        log(f"МОЗГ: обучение не запустилось ({e})")
                mind = None
            match = None

        # точки на карте сдвигаются вместе с картой
        if box_track:
            box_track[0] += cdx; box_track[1] += cdy
        if pickup:
            pickup[0] += cdx; pickup[1] += cdy

        # --- решение ---
        R = cfg["attack_range"]
        state, target = "idle", None
        move = (0.0, 0.0)
        if in_battle:
            dt = 1.0 / max(fps, 1)
            if match:
                match["max_enemies"] = max(match["max_enemies"], len(enemies))
            tgt_dist = None
            idle_ok = False          # стоять на месте - нормально (рядом с союзником)
            ally_goal = None
            if cfg["follow_ally"] and ally_track and not in_gas(ally_track[0], ally_track[1]):
                ally_goal = (ally_track[0], ally_track[1])
            def dist_(d):
                return math.hypot(center(d)[0] - mx, center(d)[1] - my) / w

            def ally_d(d):
                return math.hypot(center(d)[0] - ally_goal[0], center(d)[1] - ally_goal[1]) / w
            # --- мозг: раз в 3 с выбираем тактику по ситуации и опыту ---
            if match and now - think_t > brain.DECIDE and hp is not None:
                think_t = now
                ne_ = min(enemies_ok, key=dist_) if enemies_ok else None
                old_ = [v for t_, v in hp_hist if 1.5 < now - t_ < 4.0]
                sit = {"hp": hp, "enemy_d": dist_(ne_) if ne_ else None, "enemy_hp": enemy_hp(ne_) if ne_ else None,
                       "enemies": len(enemies_ok), "gas": gas_min if gas_min < 9 else None,
                       "box_d": min(map(dist_, boxes_ok)) if boxes_ok else None, "ally": ally_goal is not None,
                       "time": now - match["start"], "hurt": max(0.0, float(np.median(old_)) - hp) if old_ else 0.0,
                       "bush": om.in_bush(feet), "bushes": om.nearest_bush(feet, in_gas) is not None or om.in_bush(feet)}
                advice = brain.jload(os.path.join(ROOT, "advice.json"), {})
                fresh = now - advice.get("t", 0) < 10
                if mind:
                    a_ = mind.act(sit, now, advice.get("mode") if fresh else None)
                    if a_ != cfg["mode"]:
                        cfg.use(a_)
                        log(f"ТАКТИКА: {brain.NAMES[a_]} ({ {'brain': 'по опыту', 'teacher': 'совет командира', 'explore': 'проба', 'base': 'обычная'}[mind.why] })")
                try:                             # что видим - командиру
                    things = [("B", *center(d)) for d in boxes] + [("A", *center(d)) for d in allies] + \
                             [("E", *center(d)) for d in enemies] + [("M", *feet)]
                    brain.jsave(os.path.join(ROOT, "scene.json"),
                                {"t": now, "match": int(match["start"]), "map": om.ascii(gmask, things), "see": {
                                    k_: round(v_, 2) if isinstance(v_, float) else v_ for k_, v_ in sit.items()},
                                 "tactic": cfg["mode"]})
                except OSError:
                    pass
            R = cfg["attack_range"]
            enemies_t = enemies_ok
            # --- прячемся: в куст и ждём; дерёмся только с тем, кто подошёл вплотную ---
            hiding = False
            if cfg["mode"] == "hide" and not retreating:
                close_ = [d for d in enemies_ok if dist_(d) < 0.14]
                in_b = om.in_bush(feet)
                if bush_goal:
                    bush_goal[0] += cdx; bush_goal[1] += cdy
                if not in_b and (bush_goal is None or now > bush_goal[2] or in_gas(bush_goal[0], bush_goal[1])):
                    nb = om.nearest_bush(feet, in_gas)
                    bush_goal = [nb[0], nb[1], now + 5.0] if nb else None
                if not close_ and (in_b or bush_goal):
                    hiding = True
                enemies_t = close_ or enemies_ok
            else:
                bush_goal = None
            if ally_goal is not None:
                # в команде: деремся рядом с собой или рядом с союзником, за далёкими не убегаем
                enemies_t = [d for d in enemies_ok if dist_(d) < 0.30 or ally_d(d) < 0.25]
            if hiding:
                if in_b:
                    state, idle_ok = "прячусь", True
                    # раз в 5 с чуть шевелимся: за полную неподвижность игра выкидывает
                    move = wander_dir if now % 5 < 0.35 else (0.0, 0.0)
                else:
                    state, move = "бегу в кусты", (bush_goal[0] - feet[0], bush_goal[1] - feet[1])
                    target = (bush_goal[0], bush_goal[1])
            elif enemies_t and cfg["mode"] != "farm" or (enemies_t and not boxes_ok):
                if ally_goal is not None:
                    # приоритет: тот, кто бьёт союзника (рядом с ним), потом раненый, потом ближний
                    tgt = min(enemies_t, key=lambda d: dist_(d) / R
                              + cfg["low_hp_weight"] * (enemy_hp(d) if enemy_hp(d) is not None else 0.7)
                              - (1.0 if ally_d(d) < 0.15 else 0.0))
                else:
                    near_ = [d for d in enemies_t if dist_(d) < R * 2.2]
                    if near_:      # рядом несколько - берём того, кого проще добить
                        tgt = min(near_, key=lambda d: dist_(d) / R + cfg["low_hp_weight"] * (enemy_hp(d) if enemy_hp(d) is not None else 0.7))
                    else:
                        tgt = min(enemies_t, key=dist_)
                ehp = enemy_hp(tgt)
                tx, ty = center(tgt)
                dx, dy = tx - mx, ty - my
                tgt_dist = math.hypot(dx, dy) / w
                target = (tx, ty)
                if tgt_dist > R * cfg["chase_factor"]:
                    state, move = ("chase" if ally_goal is None or ally_d(tgt) >= 0.15 else "chase-защита"), (dx, dy)
                else:
                    side = 1 if int(now) % 2 == 0 else -1
                    if cfg["fight_style"] == "stick":      # танк: давим вплотную, чуть смещаясь
                        state, move = "fight", (dx - dy * side * 0.3, dy + dx * side * 0.3)
                    else:                                  # стрелок: кружим на дистанции
                        state, move = "fight", (-dy * side, dx * side)
                    if tgt_dist < R * cfg["retreat_factor"]:
                        move = (-dx + move[0] * 0.5, -dy + move[1] * 0.5)
                    if match:
                        match["fight_time"] += dt
                if state == "fight" and tgt_dist > 0.08 and not om.los(feet, (tx, ty)):
                    state, move = "fight-обход", (dx, dy)      # цель за стеной: идём к ней в обход
                tgt_ok = tgt in enemies_conf
                if active and tgt_ok and not retreating:
                    los_ok = tgt_dist < 0.08 or om.los(feet, (tx, ty))
                    if not los_ok:
                        state += " за-стеной"
                    if tgt_dist < R and los_ok and now - last["fire"] > cfg["fire_every"]:
                        keys.tap("space")
                        last["fire"] = now
                    # супер по здоровью цели
                    in_reach = cfg["super_min"] <= tgt_dist <= cfg["super_max"]
                    if cfg["super_type"] == "jump":
                        if ehp is None:
                            use_super = in_reach
                        else:          # прыгаем добить раненого или в драку с не слишком здоровым
                            use_super = in_reach and (ehp <= cfg["super_finish_hp"] or fight_back or
                                                      (ehp <= cfg["super_engage_hp"] and (hp is None or hp >= 0.5)))
                    else:              # мощный выстрел: не тратим на того, кого добьёт обычная атака
                        use_super = (tgt_dist <= cfg["super_max"] and (ehp is None or ehp >= cfg["blast_min_hp"])
                                     and (tgt_dist < 0.08 or om.los(feet, (tx, ty))))
                    if use_super and now - last["super"] > cfg["super_every"]:
                        if now - last["hyper"] > cfg["hyper_every"]:
                            keys.tap("q"); last["hyper"] = now        # гиперзаряд - вместе с супером
                        aim_at(rect, tx, ty)
                        keys.tap("e"); last["super"] = now
                    if tgt_dist < cfg["gadget_range"] and now - last["gadget"] > cfg["gadget_every"]:
                        keys.tap("f"); last["gadget"] = now
                state += f" d={tgt_dist:.2f}" + (f" ehp={ehp:.2f}" if ehp is not None else "")
            elif boxes_ok and (ally_goal is None or min(math.hypot(center(d)[0] - mx, center(d)[1] - my)
                                                         for d in boxes_ok) / w < cfg["ally_box_range"]):
                tgt = min(boxes_ok, key=lambda d: math.hypot(center(d)[0] - mx, center(d)[1] - my))
                if guard.cur and guard.cur["goal"] is not None and now - guard.cur["t"] < 1.0:
                    # обходим ящик - не переключаемся на соседний, пока не попробовали с другой стороны
                    same = [d for d in boxes_ok if math.hypot(center(d)[0] - guard.cur["x"], center(d)[1] - guard.cur["y"]) / w < 0.05]
                    tgt = same[0] if same else tgt
                tx, ty = center(tgt)
                dx, dy = tx - mx, ty - my
                tgt_dist = math.hypot(dx, dy) / w
                target = (tx, ty)
                state = f"box d={tgt_dist:.2f}"
                move = (dx, dy) if tgt_dist > R * 0.5 else (0.0, 0.0)
                box_track = [tx, ty, now]
                it = guard.pick(tx, ty, w, now)
                ring_r = max(0.055, min(0.08, R * 0.5))
                step = guard.flank_step(it, (mx, my), w, ring_r, now)
                if step is not None:
                    state = f"box-обход {it['tries']}/{guard.MAX_TRIES} d={tgt_dist:.2f}"
                    move, target = (step[0] - mx, step[1] - my), None
                elif active and not retreating:
                    firing = tgt in boxes_conf and tgt_dist < R
                    if firing and now - last["fire"] > cfg["fire_every"]:
                        keys.tap("space"); last["fire"] = now
                    bar = my_hp_bar(img, tgt[2:6], "red")
                    # глаза тоже говорят «стена» - ждём вдвое меньше
                    fdy = feet[1] - my
                    see = tgt_dist < 0.05 or om.los(feet, (tx, ty + fdy))
                    if guard.feed(it, bar[0] / w if bar else None, firing, dt, cfg["box_patience"] * (1.0 if see else 0.5)):
                        def bad_point(x, y):
                            return not (0.03 * w < x < 0.97 * w and hud * h < y < 0.95 * h) or in_gas(x, y)

                        def cost_point(x, y, bx, by):
                            if om.walk is None:
                                return 0.0
                            return (1.5 if om._is_wall(x * om.s, (y + fdy) * om.s) else 0.0) \
                                + (0.8 if not om.los((x, y + fdy), (bx, by + fdy)) else 0.0)
                        if om.blame(feet, (tx, ty + fdy), 2):
                            log("Запомнил, как выглядят стены на этой карте")
                        if guard.flank(it, (mx, my), w, ring_r, now, bad_point, cost_point):
                            log(f"Бью ящик, а здоровье не падает - там стена. Меняю сторону ({it['tries']}/{guard.MAX_TRIES})")
                        else:
                            log("Ящик не пробить ни с одной стороны - бросаю его на 20 с")
                            it["tries"], it["bad"], it["goal"] = 0, [], None
                            ignore.append([tx, ty, now + 20.0])
                            last["wander"] = 0
            elif ally_goal is not None:
                ax_, ay_ = ally_goal
                ad = math.hypot(ax_ - mx, ay_ - my) / w
                seen = bool(allies_conf)
                if ad > cfg["ally_far"] or (not seen and ad > 0.03):
                    state, move = f"follow d={ad:.2f}" + ("" if seen else " (где-был)"), (ax_ - mx, ay_ - my)
                    target = (ax_, ay_)
                else:
                    state, move = f"с-союзником d={ad:.2f}", (0.0, 0.0)
                    idle_ok = True
                    if seen and ad < cfg["ally_near"]:   # слишком близко - чуть отходим, не толкаемся
                        move = (mx - ax_, my - ay_)
            else:
                if now - last["wander"] > cfg["wander_change"]:
                    # плавный поворот вместо разворота на 180 - меньше хождения туда-сюда
                    a = math.atan2(wander_dir[1], wander_dir[0]) + random.choice([1, -1]) * math.radians(random.uniform(30, 100))
                    wander_dir = (math.cos(a), math.sin(a))
                    last["wander"] = now
                state, move = "wander", wander_dir
                go = advice.get("go") if mind and mind.ep and mind.ep["arm"] == "learn" and now - advice.get("t", 0) < 9 else None
                if go:                          # командир подсказал, в какую сторону идти
                    gv = (go[0] * w - mx, go[1] * h - my)
                    if math.hypot(*gv) / w > 0.08 and not in_gas(go[0] * w, go[1] * h):
                        state, move = "иду, куда сказал командир", gv

            # --- ящик пропал рядом с нами = сломан -> идём за кубком ---
            if box_track and not state.startswith("box") and now - box_track[2] > 0.4:
                if now - box_track[2] < 3 and math.hypot(box_track[0] - mx, box_track[1] - my) / w < 0.2:
                    pickup = [box_track[0], box_track[1], now + cfg["pickup_time"]]
                box_track = None
            if pickup:
                pd = math.hypot(pickup[0] - mx, pickup[1] - my) / w
                close_enemy = tgt_dist is not None and state.startswith(("fight", "chase")) and tgt_dist < R * 1.5
                if now > pickup[2] or pd < 0.025 or in_gas(pickup[0], pickup[1]):
                    pickup = None
                elif not close_enemy:
                    state, move = f"pickup d={pd:.2f}", (pickup[0] - mx, pickup[1] - my)
                    target = (pickup[0], pickup[1])

            if duel:
                state = "DUEL " + state
            elif fight_back:
                state = "ОТБИВАЮСЬ " + state
            # --- мало здоровья / резкий урон: не атакуем, уходим от врагов ---
            if retreating:
                if match and hp is not None:
                    match["hp_min"] = min(match["hp_min"], hp)
                if enemies:
                    ax = sum((mx - center(d)[0]) / max(math.hypot(mx - center(d)[0], my - center(d)[1]), 1) ** 2 for d in enemies)
                    ay = sum((my - center(d)[1]) / max(math.hypot(mx - center(d)[0], my - center(d)[1]), 1) ** 2 for d in enemies)
                    move = norm((ax, ay))
                    if ally_goal is not None:             # отступаем к союзнику, если он не за врагами
                        to_ally = norm((ally_goal[0] - mx, ally_goal[1] - my))
                        if to_ally[0] * move[0] + to_ally[1] * move[1] > -0.3:
                            move = norm((move[0] + 0.7 * to_ally[0], move[1] + 0.7 * to_ally[1]))
                    # уходя, слегка петляем, чтобы в спину попадали реже
                    side = 1 if int(now * 2) % 2 == 0 else -1
                    move = (move[0] - move[1] * 0.35 * side, move[1] + move[0] * 0.35 * side)
                elif not state.startswith("pickup"):
                    old_hp = [v for t_, v in hp_hist if 0.8 < now - t_ <= 1.4]
                    hurt = hp is not None and old_hp and float(np.median(old_hp)) - hp > 0.06
                    if hurt:
                        # врагов не видно, а здоровье падает - бьют из куста: не стоим, уходим
                        if last_enemy and now - last_enemy[2] < 6:
                            move = norm((mx - last_enemy[0], my - last_enemy[1]))
                        else:
                            move = wander_dir
                    else:
                        move = (0.0, 0.0)           # врагов не видно и не бьют - стоим и восстанавливаемся
                state = f"RETREAT hp={hp:.2f}" if hp is not None else "RETREAT"
                target = None
            elif match and hp is not None:
                match["hp_min"] = min(match["hp_min"], hp)

            # --- газ важнее всего ---
            if gas_min < cfg["gas_danger"]:
                escaping = True
            elif gas_min > cfg["gas_danger"] + cfg["gas_exit_margin"]:
                escaping = False                   # отошли с запасом - можно снова к целям
            if escaping:
                if escape_hold and now < escape_hold[1]:
                    escape_ang = escape_hold[0]
                else:
                    escape_ang = gas_escape(gmask, w, (mx, my), gas_r0, gas_away, gas_hud_y, steer, om, feet,
                                            escape_ang, now)
                state = f"ESCAPE GAS g={gas_min:.2f}"
                move = (math.cos(escape_ang), math.sin(escape_ang))
                target = None
                if match:
                    match["gas_time"] += dt
            else:
                escape_ang = escape_hold = None
            if escaping:
                pass
            elif gas_push != (0.0, 0.0) and move != (0.0, 0.0):
                mv = norm(move)
                dot = mv[0] * gas_push[0] + mv[1] * gas_push[1]
                if dot < 0:      # хотим идти в сторону газа - убираем эту составляющую
                    mv = (mv[0] - dot * gas_push[0], mv[1] - dot * gas_push[1])
                move = (mv[0] + 0.6 * gas_push[0], mv[1] + 0.6 * gas_push[1])
                state += " gas-aware"
                if state.startswith("wander"):
                    wander_dir = norm(move)

            # --- застревание: по сдвигу карты, а не по позиции на экране ---
            moving = bool(move_keys(*move)) and active
            motion.append((now, cdx, cdy, mx, my, moving, cam_ok))
            sw = cfg["stuck_window"] * (0.5 if escaping else 1.0)     # в газе каждая секунда дорога
            motion = [p for p in motion if now - p[0] < sw]
            if (len(motion) > 3 and all(p[5] for p in motion) and sum(p[6] for p in motion) >= 0.8 * len(motion)
                    and now - motion[0][0] > sw * 0.8):
                cam_sum = (sum(p[1] for p in motion[1:]), sum(p[2] for p in motion[1:]))
                me_shift = (motion[-1][3] - motion[0][3], motion[-1][4] - motion[0][4])
                world = math.hypot(me_shift[0] - cam_sum[0], me_shift[1] - cam_sum[1]) / w
                if world < cfg["stuck_min_move"] * (0.6 if escaping else 1.0):
                    steer.on_stuck(math.atan2(move[1], move[0]), w, now)
                    a_ = math.atan2(move[1], move[0])        # упёрлись: что перед нами?
                    om.blame((feet[0] + math.cos(a_) * 0.02 * w, feet[1] + math.sin(a_) * 0.02 * w),
                             (feet[0] + math.cos(a_) * 0.06 * w, feet[1] + math.sin(a_) * 0.06 * w), 1)
                    if escaping:
                        a0 = math.atan2(move[1], move[0])
                        if escape_hold and now < escape_hold[1] + 1.0:
                            side = escape_hold[2]                  # та же сторона, доворачиваем сильнее
                            na = escape_hold[0] + side * math.radians(45)
                        else:                                       # сторона, где газ кончается быстрее
                            ex = {sd: gas_ray(gmask, w, (mx, my), a0 + sd * math.pi / 2, gas_r0, 0.35, gas_hud_y)[1]
                                  for sd in (1, -1)}
                            side = min(ex, key=ex.get)
                            na = a0 + side * math.pi / 2
                        escape_hold = [na, now + 0.8, side]
                    motion.clear()
                    if match:
                        match["stuck"] += 1
            # --- не можем дойти до цели (стена, вода) - на время бросаем её, а не топчемся ---
            goal_d = math.hypot(target[0] - mx, target[1] - my) / w if target else None
            far_enough = goal_d is not None and goal_d > (R * 0.8 if state.startswith(("chase", "fight")) else 0.06)
            if not escaping and not retreating and far_enough and move != (0.0, 0.0) \
                    and state.startswith(("chase", "box", "pickup", "fight-обход", "follow")):
                if prog and math.hypot(target[0] - prog[0], target[1] - prog[1]) / w < 0.08:
                    prog[0], prog[1] = target
                    prog[4].append((now, steer.pos[0], steer.pos[1]))
                    prog[4] = [q for q in prog[4] if now - q[0] < cfg["give_up_time"]]
                    # топчемся на пятачке (а не обходим стену - при обходе мы перемещаемся, хоть и не к цели)
                    spread = max(math.hypot(q[1] - steer.pos[0], q[2] - steer.pos[1]) for q in prog[4]) / w
                    if goal_d < prog[2] - 0.02:
                        prog[2], prog[3] = goal_d, now
                    elif (now - prog[3] > cfg["give_up_time"] and spread < 0.07) or now - prog[3] > 10.0:
                        ignore.append([target[0], target[1], now + 8.0])
                        log(f"Не могу подойти к цели ({state.split()[0]}) - топчусь на месте, пока ищу другую")
                        if state.startswith("pickup"):
                            pickup = None
                        prog = None
                        a = math.atan2(move[1], move[0]) + math.pi + random.uniform(-0.8, 0.8)
                        wander_dir = (math.cos(a), math.sin(a))
                        last["wander"] = now
                else:
                    prog = [target[0], target[1], goal_d, now, [(now, steer.pos[0], steer.pos[1])]]
            else:
                prog = None

            # обход ВИДИМЫХ преград по картинке (в газе цвета пола неверные - там не используем)
            if move != (0.0, 0.0) and not escaping:
                gdist = math.hypot(target[0] - mx, target[1] - my) / w if target else 0.2
                vang, detour = om.heading(feet, math.atan2(move[1], move[0]), gdist, now=now)
                if detour:
                    move = (math.cos(vang), math.sin(vang))
                    state += " вид-обход"
            # курс с учётом обхода препятствий (если всё же упёрлись в то, чего не увидели);
            # при бегстве из газа тупики уже учтены в выборе направления
            if move != (0.0, 0.0) and not escaping:
                ang = steer.heading(math.atan2(move[1], move[0]), w, now)
                move = (math.cos(ang), math.sin(ang))
                if steer.side:
                    state += f" obhod{'R' if steer.side > 0 else 'L'}{math.degrees(steer.offset):.0f}"
            # последняя проверка: что бы ни решили обходы, в газ не заходим
            if move != (0.0, 0.0) and not escaping and gas_min < cfg["gas_radius"]:
                a0 = math.atan2(move[1], move[0])
                safe = None
                for off in [0] + [s_ * k_ * 15 for k_ in range(1, 13) for s_ in (1, -1)]:
                    a = a0 + math.radians(off)
                    hit, _ = gas_ray(gmask, w, (mx, my), a, gas_r0, 0.12, gas_hud_y)
                    if hit >= 0.10:
                        safe = a
                        break
                if safe is None:
                    safe = gas_escape(gmask, w, (mx, my), gas_r0, gas_away, gas_hud_y, steer, om, feet, None, now)
                if abs((safe - a0 + math.pi) % (2 * math.pi) - math.pi) > 1e-3:
                    move = (math.cos(safe), math.sin(safe))
                    state += " мимо-газа"

            # --- ничего не делаем дольше 2.5 с (не отступаем, не ждём восстановления) - шевелимся ---
            if active and not retreating and (move_keys(*move) or now - last["fire"] < 1.0):
                last_act = now
            if idle_ok:
                last_act = now
            if active and not retreating and now - last_act > 2.5 and not move_keys(*move):
                if box_track and now - box_track[2] < 2 and math.hypot(box_track[0] - mx, box_track[1] - my) / w < R:
                    if now - last["fire"] > cfg["fire_every"]:
                        keys.tap("space"); last["fire"] = now    # стоим у ящика - бьём его
                    move = (box_track[0] - mx, box_track[1] - my)
                else:
                    move = wander_dir
                state += " шевелюсь"

        keys.set_move(move_keys(*move) if active else set())

        # --- статус ---
        frames += 1
        if now - t_fps >= 1:
            fps, frames, t_fps = frames / (now - t_fps), 0, now
        if now - last["status"] > 1.0:
            last["status"] = now
            st = {"t": time.strftime("%H:%M:%S"), "active": active, "in_battle": in_battle, "mode": cfg["mode"],
                  "state": state, "me_visible": bool(mes), "enemies": len(enemies), "enemies_reachable": len(enemies_ok),
                  "boxes": len(boxes), "hp": round(hp, 2) if hp is not None else None,
                  "retreating": retreating, "duel": duel, "fight_back": fight_back, "walls_known": om.walk is not None, "gas_nearest": round(gas_min, 3) if gas_min < 9 else None, "fps": round(fps, 1), "speed": prof.text}
            try:
                with open(STATUS_PATH + ".tmp", "w", encoding="utf-8") as f:
                    json.dump(st, f, ensure_ascii=False)
                os.replace(STATUS_PATH + ".tmp", STATUS_PATH)
            except OSError:
                pass
            gas_txt = f"{gas_min:.2f}" if gas_min < 9 else "-"
            hp_txt = f"{hp:.2f}" if hp is not None else "-"
            log(f"{'АКТИВЕН' if active else 'ждёт  '} {state:30s} hp={hp_txt} враги={len(enemies)} ящики={len(boxes)} "
                f"газ={gas_txt} keys={''.join(sorted(keys.held)) or '-'} fps={fps:.0f}")

        prof.lap("решение")
        prof.frame()
        # --- картинка (рисуем на уменьшенной копии и не каждый кадр - так быстрее) ---
        if now - last.get("vis", 0) < 1.0 / max(cfg["preview_fps"], 1):
            continue
        last["vis"] = now
        pw = cfg["preview_w"]
        k = pw / w
        vis = cv2.resize(img, (pw, int(h * k)), interpolation=cv2.INTER_AREA)
        om.overlay(vis)
        if len(gx):
            gm = cv2.resize(gmask, (vis.shape[1], vis.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
            vis[gm] = (vis[gm] // 2 + np.array([127, 0, 127], np.uint8))
        P = lambda x, y: (int(x * k), int(y * k))
        for cls, s_, x1, y1, x2, y2 in dets:
            col = {"me": (80, 220, 80), "ally": (255, 200, 60), "enemy": (60, 60, 255), "box": (0, 200, 255)}[cls]
            cv2.rectangle(vis, P(x1, y1), P(x2, y2), col, 2)
        cv2.circle(vis, P(mx, my), int(R * w * k), (200, 200, 200), 1)
        if target:
            cv2.line(vis, P(mx, my), P(*target), (0, 255, 255), 2)
        if ally_track and cfg["follow_ally"]:
            cv2.circle(vis, P(ally_track[0], ally_track[1]), int(cfg["ally_far"] * w * k), (255, 200, 60), 1)
        if move != (0.0, 0.0):
            mv = norm(move)
            cv2.arrowedLine(vis, P(mx, my), P(mx + mv[0] * 150, my + mv[1] * 150), (255, 255, 0), 2)
        label = "PAUSED" if paused else ("ACTIVE" if active else "WAIT (click BlueStacks)")
        cv2.putText(vis, f"{label} [{cfg['mode']}] {state} fps {fps:.0f}", (8, vis.shape[0] - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
        if state.startswith("ESCAPE") and now - last.get("gas_shot", 0) > 10 and cfg["debug_shots"] != "off":
            last["gas_shot"] = now              # кадр для проверки: правда ли там газ
            os.makedirs(os.path.join(ROOT, "debug"), exist_ok=True)
            cv2.imwrite(os.path.join(ROOT, "debug", time.strftime("gas_%H%M%S.jpg")), vis)
        cv2.imshow("bot", vis)
        cv2.waitKey(1)
        prof.lap("окно")

    keys.release_all()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        err = traceback.format_exc()
        print(err)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(err)
    finally:
        try:
            for k in SC.values():
                _send(k, True)
        except Exception:
            pass
