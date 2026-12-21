"""Первый играющий бот для Brawl Stars (Шелли, простые правила).

Видит игру через YOLO (models/bs_v1.pt), жмёт клавиши BlueStacks:
  WASD - движение, Space - атака (автоприцел), E - супер, F - гаджет, Q - гиперзаряд.

Безопасность:
  * клавиши жмутся ТОЛЬКО когда окно BlueStacks активно (кликни на другое окно - бот замрёт);
  * F8 - пауза / продолжить, F9 - выход.
"""
import ctypes
import ctypes.wintypes as wt
import math
import os
import random
import time

import cv2
import mss
import numpy as np
from ultralytics import YOLO

from live_view import find_bluestacks, client_rect

ROOT = os.environ.get("BS_ROOT") or os.path.dirname(os.path.abspath(__file__))  # общая папка бота (задаёт приложение)
MODEL = os.environ.get("BS_MODEL") or os.path.join(ROOT, "models", "bs_v1.pt")  # модель YOLO (выбирается в приложении)
LOG = os.path.join(ROOT, "bot_log.txt")

# ---- настройки, которые будем подкручивать по результатам ----
HUD_TOP = 0.13          # верх экрана - интерфейс
CONF = 0.40
ATTACK_RANGE = 0.22     # дальность атаки Шелли в долях ширины окна
FIRE_EVERY = 0.30       # с
SUPER_EVERY = 1.0
GADGET_EVERY = 6.0
HYPER_EVERY = 3.0
WANDER_CHANGE = 2.5
PREVIEW_W = 640

# ---- клавиатура через SendInput со скан-кодами (BlueStacks их понимает) ----
user32 = ctypes.windll.user32
SC = {"w": 0x11, "a": 0x1E, "s": 0x1F, "d": 0x20, "space": 0x39, "e": 0x12, "f": 0x21, "q": 0x10}
VK_F8, VK_F9 = 0x77, 0x78
KEYEVENTF_SCANCODE, KEYEVENTF_KEYUP = 0x0008, 0x0002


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
    flags = KEYEVENTF_SCANCODE | (KEYEVENTF_KEYUP if up else 0)
    inp = INPUT(type=1, u=_U(ki=KEYBDINPUT(0, scan, flags, 0, None)))
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


class Keys:
    def __init__(self):
        self.held = set()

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

    def release_all(self):
        self.set_move(set())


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


def center(d):
    return (d[2] + d[4]) / 2, (d[3] + d[5]) / 2


def main():
    open(LOG, "w").close()
    hwnd, title = find_bluestacks()
    if hwnd is None:
        log("Не нашёл окно BlueStacks")
        return
    log(f"Окно: {title}. Кликни по BlueStacks, чтобы бот начал. F8 - пауза, F9 - выход.")

    model = YOLO(MODEL)
    names = model.names
    sct = mss.MSS() if hasattr(mss, "MSS") else mss.mss()
    keys = Keys()
    cv2.namedWindow("bot", cv2.WINDOW_NORMAL)
    cv2.moveWindow("bot", 0, 0)

    paused = False
    last = {"fire": 0, "super": 0, "gadget": 0, "hyper": 0, "status": 0, "wander": 0}
    wander_dir = (1.0, 0.0)
    unstuck_until, unstuck_dir = 0, (0.0, 0.0)
    me_hist = []            # (t, x, y)
    no_me_since = None
    frames, t_fps, fps = 0, time.time(), 0.0

    while True:
        if pressed_once(VK_F9):
            log("F9 - выход")
            break
        if pressed_once(VK_F8):
            paused = not paused
            log("ПАУЗА" if paused else "ПРОДОЛЖАЮ")

        rect = client_rect(hwnd)
        if rect["width"] < 100:
            keys.release_all()
            time.sleep(0.2)
            continue
        img = np.ascontiguousarray(np.asarray(sct.grab(rect))[:, :, :3])
        h, w = img.shape[:2]
        r = model.predict(img, imgsz=960, conf=CONF, device=0, verbose=False)[0]

        dets = []
        for b, c, s in zip(r.boxes.xyxy.cpu().numpy(), r.boxes.cls.cpu().numpy(), r.boxes.conf.cpu().numpy()):
            x1, y1, x2, y2 = map(float, b)
            if (y1 + y2) / 2 < HUD_TOP * h:
                continue
            dets.append((names[int(c)], float(s), x1, y1, x2, y2))

        now = time.time()
        mes = sorted([d for d in dets if d[0] == "me"], key=lambda d: -d[1])
        enemies = [d for d in dets if d[0] == "enemy"]
        boxes = [d for d in dets if d[0] == "box"]

        if mes:
            mx, my = center(mes[0])
            no_me_since = None
            me_hist.append((now, mx, my))
        else:
            mx, my = w / 2, h * 0.55       # камера держит игрока примерно в центре
            no_me_since = no_me_since or now
        me_hist = [p for p in me_hist if now - p[0] < 1.2]

        in_battle = not (no_me_since and now - no_me_since > 3 and not enemies)
        active = user32.GetForegroundWindow() == hwnd and not paused and in_battle

        state, target = "idle", None
        move = (0.0, 0.0)
        if in_battle:
            if enemies:
                tgt = min(enemies, key=lambda d: math.hypot(center(d)[0] - mx, center(d)[1] - my))
                tx, ty = center(tgt)
                dx, dy = tx - mx, ty - my
                dist = math.hypot(dx, dy) / w
                target = (tx, ty)
                if dist > ATTACK_RANGE * 0.85:
                    state, move = "chase", (dx, dy)
                else:
                    # в зоне атаки: двигаемся боком, чтобы уворачиваться
                    side = 1 if int(now) % 2 == 0 else -1
                    state, move = "fight", (-dy * side, dx * side)
                    if dist < ATTACK_RANGE * 0.35:
                        move = (-dx + move[0] * 0.5, -dy + move[1] * 0.5)   # слишком близко - отступаем
                if active and dist < ATTACK_RANGE:
                    if now - last["fire"] > FIRE_EVERY:
                        keys.tap("space"); last["fire"] = now
                    if dist < ATTACK_RANGE * 0.75 and now - last["super"] > SUPER_EVERY:
                        keys.tap("e"); last["super"] = now
                    if now - last["hyper"] > HYPER_EVERY:
                        keys.tap("q"); last["hyper"] = now
                    if dist < ATTACK_RANGE * 0.5 and now - last["gadget"] > GADGET_EVERY:
                        keys.tap("f"); last["gadget"] = now
                state += f" d={dist:.2f}"
            elif boxes:
                tgt = min(boxes, key=lambda d: math.hypot(center(d)[0] - mx, center(d)[1] - my))
                tx, ty = center(tgt)
                dx, dy = tx - mx, ty - my
                dist = math.hypot(dx, dy) / w
                target = (tx, ty)
                state = f"box d={dist:.2f}"
                move = (dx, dy) if dist > ATTACK_RANGE * 0.5 else (0.0, 0.0)
                if active and dist < ATTACK_RANGE and now - last["fire"] > FIRE_EVERY:
                    keys.tap("space"); last["fire"] = now
            else:
                if now - last["wander"] > WANDER_CHANGE:
                    a = random.uniform(0, 2 * math.pi)
                    wander_dir = (math.cos(a), math.sin(a))
                    last["wander"] = now
                state, move = "wander", wander_dir

            # застряли в стене: хотим двигаться, а позиция почти не меняется
            if move != (0.0, 0.0) and len(me_hist) > 5 and now - me_hist[0][0] > 0.9:
                shift = math.hypot(me_hist[-1][1] - me_hist[0][1], me_hist[-1][2] - me_hist[0][2]) / w
                if shift < 0.01 and now > unstuck_until:
                    a = random.uniform(0, 2 * math.pi)
                    unstuck_dir, unstuck_until = (math.cos(a), math.sin(a)), now + 0.8
                    me_hist.clear()
            if now < unstuck_until:
                move, state = unstuck_dir, state + " unstuck"

        keys.set_move(move_keys(*move) if active else set())

        frames += 1
        if now - t_fps >= 1:
            fps, frames, t_fps = frames / (now - t_fps), 0, now
        if now - last["status"] > 1.0:
            last["status"] = now
            log(f"{'АКТИВЕН' if active else 'ждёт  '} {state:22s} враги={len(enemies)} ящики={len(boxes)} "
                f"keys={''.join(sorted(keys.held)) or '-'} fps={fps:.0f}")

        vis = img.copy()
        for cls, s, x1, y1, x2, y2 in dets:
            col = {"me": (80, 220, 80), "ally": (255, 200, 60), "enemy": (60, 60, 255), "box": (0, 200, 255)}[cls]
            cv2.rectangle(vis, (int(x1), int(y1)), (int(x2), int(y2)), col, 3)
        cv2.circle(vis, (int(mx), int(my)), int(ATTACK_RANGE * w), (200, 200, 200), 2)
        if target:
            cv2.line(vis, (int(mx), int(my)), (int(target[0]), int(target[1])), (0, 255, 255), 3)
        cv2.putText(vis, f"{'ACTIVE' if active else 'WAIT (click BlueStacks)' if not paused else 'PAUSED'}  "
                         f"{state}  fps {fps:.0f}", (20, h - 30), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (255, 255, 255), 3)
        cv2.imshow("bot", cv2.resize(vis, (PREVIEW_W, int(h * PREVIEW_W / w))))
        cv2.waitKey(1)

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
