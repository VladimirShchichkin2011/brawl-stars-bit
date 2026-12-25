"""Здоровье своего бойца ЧИСЛОМ (v6.3): читаем цифры над полоской.

Полоска показывает только долю, а доля у танка и у стрелка значит разное. К тому же ниже ~20% полоска
желтеет и краснеет, и по зелёному цвету её не видно - бот не знал о своём здоровье как раз перед гибелью.
Цифры читает та же OCR, что и надписи, но только распознавание одной строчки (~10 мс), в отдельном потоке.
"""
import re
import threading
import time
from collections import deque

import cv2
import numpy as np

BAR_Y = 0.0283              # полоска обычно на столько ниже верха рамки бойца (доли ширины кадра)


def digits_row(img, box, bar_y=None):
    """Строчка с числом над полоской, белым по тёмному. bar_y - где нашли полоску (или None)."""
    h, w = img.shape[:2]
    x1, y1, x2, _ = box
    cx, y = (x1 + x2) / 2, y1 + BAR_Y * w
    if bar_y is not None and abs(bar_y - y) < 0.007 * w:       # далеко от обычного места - это не полоска
        y = bar_y
    c = img[int(max(0, y - 0.0205 * w)):int(max(0, y - 0.0015 * w)), int(max(0, cx - 0.03 * w)):int(max(0, min(w, cx + 0.03 * w)))]
    if c.shape[0] < 8 or c.shape[1] < 20:
        return None
    # самый слабый канал: белые цифры остаются яркими, зелёная/жёлтая/красная полоска и имя - гаснут
    g = cv2.resize(c.min(axis=2), (int(48 * c.shape[1] / c.shape[0]), 48), interpolation=cv2.INTER_CUBIC)
    return cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)


def parse(text, score):
    """Число здоровья или None."""
    t = re.sub(r"[^0-9]+$|^[^0-9]+", "", text.replace(" ", ""))
    if score < 0.55 or not re.fullmatch(r"[1-9]\d{1,4}", t):
        return None
    return int(t)


class HpReader:
    def __init__(self, engine):
        self.rec = getattr(engine, "text_recognizer", None) or getattr(engine, "text_rec", None)
        self.row, self.new = None, threading.Event()
        self.lock = threading.Lock()
        self.reads = deque(maxlen=6)          # (t кадра, число, доля по полоске в тот момент или None)
        self.reset()
        if self.rec is not None:
            threading.Thread(target=self._loop, daemon=True).start()

    def reset(self):
        """Новый матч: полное здоровье другое."""
        with self.lock:
            self.reads.clear()
            self.fulls = deque(maxlen=9)
            self.full = None                  # полное здоровье числом
            self.last_t = 0.0

    def feed(self, img, box, bar_y, frac, now):
        """Отдаём кадр на чтение (не чаще 8 раз в секунду, поток сам берёт самый свежий)."""
        if self.rec is None or now - self.last_t < 0.12:
            return
        row = digits_row(img, box, bar_y)
        if row is not None:
            self.last_t = now
            self.row = (row, now, frac)
            self.new.set()

    def _loop(self):
        while True:
            self.new.wait()
            self.new.clear()
            row, t, frac = self.row
            try:
                r = self.rec([row])[0][0]
                v = parse(str(r[0]), float(r[1]))
            except Exception:
                v = None
            if v is not None:
                self.add(t, v, frac)
            time.sleep(0.02)

    def add(self, t, v, frac):
        with self.lock:
            if frac is not None and frac > 0.35 and v >= 1000:      # число и полоска вместе дают полное здоровье
                self.fulls.append(v / frac)
                if len(self.fulls) >= 3:
                    self.full = float(np.median(self.fulls))
            self.reads.append((t, v, frac))

    def value(self, now):
        """(здоровье числом или None, полное здоровье или None). Верим числу, если оно сходится с полоской
        или его прочитали два раза подряд: одна ошибка OCR (потерянная цифра) не должна пугать бота."""
        with self.lock:
            R = [r for r in self.reads if now - r[0] < 0.9]
            full = self.full
        for n in range(len(R) - 1, -1, -1):                 # самое свежее число, которому можно верить
            t, v, frac = R[n]
            if full and v > full * 1.12:
                continue                                    # к числу прилип край полоски
            if full and frac is not None and abs(v / full - frac) < 0.12:
                return v, full
            if full and frac is not None and v < 1000 and frac > 0.12 and any(
                    abs(v * k_ / full - frac) < 0.12 for k_ in (10, 100)):
                continue                                    # потерялась последняя цифра: 2209 прочитали как 220
            if n and abs(R[n - 1][1] - v) <= 0.35 * max(v, R[n - 1][1], 400) and (frac is None or full is None or frac < 0.35):
                return v, full                              # полоски не видно или она почти пустая
        return None, full
