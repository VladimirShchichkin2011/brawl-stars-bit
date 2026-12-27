"""Живой просмотр: захват окна BlueStacks + рамки YOLO + FPS.
Ничего не нажимает, только смотрит. Выход: клавиша Q в окне просмотра.

Раскладка BlueStacks (со скрина пользователя), понадобится для бота:
  WASD    - движение
  Space   - атака (автоприцел), ЛКМ - прицельная атака
  E       - супер (автоприцел), Shift - прицельный супер
  F       - гаджет
  Q       - гиперзаряд
"""
import ctypes
import ctypes.wintypes as wt
import os
import sys
import time

import cv2
import mss
import numpy as np
from ultralytics import YOLO

ROOT = os.environ.get("BS_ROOT") or os.path.dirname(os.path.abspath(__file__))  # общая папка бота (задаёт приложение)
MODEL = os.environ.get("BS_MODEL") or os.path.join(ROOT, "models", "bs_v1.pt")  # модель YOLO (выбирается в приложении)
HUD_TOP = 0.13      # верхние 13% экрана - панель интерфейса, там не бойцы
CONF = 0.40
PREVIEW_W = 800

COLORS = {"me": (80, 220, 80), "ally": (255, 200, 60), "enemy": (60, 60, 255), "box": (0, 200, 255)}

user32 = ctypes.windll.user32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)   # реальные пиксели при масштабе 125/150%
except Exception:
    user32.SetProcessDPIAware()


def find_bluestacks():
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        t = buf.value
        if "BlueStacks" in t and "Manager" not in t:
            r = wt.RECT()
            user32.GetClientRect(hwnd, ctypes.byref(r))
            found.append((r.right * r.bottom, hwnd, t))
        return True

    user32.EnumWindows(cb, 0)
    if not found:
        return None, None
    found.sort(reverse=True)
    return found[0][1], found[0][2]


def client_rect(hwnd):
    r = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    pt = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    return {"left": pt.x, "top": pt.y, "width": r.right, "height": r.bottom}


def main():
    hwnd, title = find_bluestacks()
    if hwnd is None:
        print("Не нашёл окно BlueStacks. Запусти BlueStacks и игру.")
        sys.exit(1)
    print(f"Окно: {title}")

    model = YOLO(MODEL)
    names = model.names
    sct = mss.MSS() if hasattr(mss, "MSS") else mss.mss()
    cv2.namedWindow("bot view", cv2.WINDOW_NORMAL)
    cv2.moveWindow("bot view", 0, 0)

    t_last, frames, fps = time.time(), 0, 0.0
    t_status = 0
    while True:
        rect = client_rect(hwnd)
        if rect["width"] < 100:
            time.sleep(0.2)
            continue
        img = np.asarray(sct.grab(rect))[:, :, :3]
        img = np.ascontiguousarray(img)
        h, w = img.shape[:2]

        t0 = time.time()
        r = model.predict(img, imgsz=960, conf=CONF, device=0, verbose=False)[0]
        infer_ms = (time.time() - t0) * 1000

        dets = []
        for b, c, s in zip(r.boxes.xyxy.cpu().numpy(), r.boxes.cls.cpu().numpy(), r.boxes.conf.cpu().numpy()):
            x1, y1, x2, y2 = b
            cls = names[int(c)]
            hud = (y1 + y2) / 2 < HUD_TOP * h
            dets.append((cls, float(s), x1, y1, x2, y2, hud))

        vis = img.copy()
        cv2.line(vis, (0, int(HUD_TOP * h)), (w, int(HUD_TOP * h)), (120, 120, 120), 2)
        for cls, s, x1, y1, x2, y2, hud in dets:
            col = (128, 128, 128) if hud else COLORS.get(cls, (255, 255, 255))
            cv2.rectangle(vis, (int(x1), int(y1)), (int(x2), int(y2)), col, 3)
            label = f"{'HUD ' if hud else ''}{cls} {s:.2f}"
            cv2.putText(vis, label, (int(x1), max(20, int(y1) - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.9, col, 2)

        frames += 1
        if time.time() - t_last >= 1.0:
            fps = frames / (time.time() - t_last)
            frames, t_last = 0, time.time()
        cv2.putText(vis, f"FPS {fps:.0f}  model {infer_ms:.0f} ms", (20, h - 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 3)

        # раз в секунду - короткий статус (так YOLO потом будет докладывать LLM)
        if time.time() - t_status > 1.0:
            t_status = time.time()
            game = [d for d in dets if not d[6]]
            me = [d for d in game if d[0] == "me"]
            cnt = {k: sum(1 for d in game if d[0] == k) for k in ("ally", "enemy", "box")}
            msg = f"me={'да' if me else 'нет'} союзники={cnt['ally']} враги={cnt['enemy']} ящики={cnt['box']}"
            if me:
                mx, my = (me[0][2] + me[0][4]) / 2, (me[0][3] + me[0][5]) / 2
                en = [((d[2] + d[4]) / 2 - mx, (d[3] + d[5]) / 2 - my) for d in game if d[0] == "enemy"]
                if en:
                    dist = min((dx * dx + dy * dy) ** 0.5 for dx, dy in en) / w
                    msg += f"  ближайший враг: {dist:.2f} ширины экрана"
            print(msg, flush=True)

        ph = int(h * PREVIEW_W / w)
        cv2.imshow("bot view", cv2.resize(vis, (PREVIEW_W, ph)))
        if cv2.waitKey(1) & 0xFF in (ord("q"), ord("Q")):
            break
        if cv2.getWindowProperty("bot view", cv2.WND_PROP_VISIBLE) < 1:
            break

    cv2.destroyAllWindows()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        err = traceback.format_exc()
        print(err)
        with open(os.path.join(ROOT, "live_view_log.txt"), "w", encoding="utf-8") as f:
            f.write(err)
