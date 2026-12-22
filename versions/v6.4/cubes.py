"""Кубики усиления (v6.4): модель bs_v2 их видит, здесь - память о них и выбор, к какому идти.

Кубик помним в координатах карты: он не пропадает из-за одного мигнувшего кадра, и к нему идём, пока он лежит.
Исчез с видимого места - значит, его подобрали (мы или другой).
"""
import math


class Cubes:
    def __init__(self):
        self.items = []            # {x, y (мир), t - когда видели, n - сколько раз, off - до какого времени не ходим}
        self.cur = None            # к какому идём
        self.taken = 0             # сколько подобрали сами за матч

    def update(self, pts, now, w, me, visible):
        """pts - кубики этого кадра (мир), me - мы (мир), visible(x, y) - видно ли сейчас это место карты."""
        for x, y in pts:
            m = min(self.items, key=lambda c: math.hypot(c["x"] - x, c["y"] - y), default=None)
            if m is not None and m["t"] < now and math.hypot(m["x"] - x, m["y"] - y) / w < 0.03:
                m.update(x=x, y=y, t=now, n=m["n"] + 1)
            else:
                self.items.append({"x": x, "y": y, "t": now, "n": 1, "off": 0.0})
        keep = []
        for c in self.items:
            miss = now - c["t"]
            near = math.hypot(c["x"] - me[0], c["y"] - me[1]) / w < 0.05
            if near and miss > 0.25:                     # были прямо на нём, и его не стало - подобрали
                self.taken += c["n"] >= 3
            elif visible(c["x"], c["y"]) and miss > (0.6 if c["n"] >= 3 else 0.2):
                pass                                     # место видно, а кубика нет - забрали другие
            elif miss < 20:
                keep.append(c)
        self.items = keep
        if self.cur is not None and not any(c is self.cur for c in keep):
            self.cur = None

    def pick(self, me, enemies, now, w, bad):
        """Лучший кубик или None. enemies - враги (мир), bad(x, y) - туда нельзя (газ)."""
        best, bs = None, 1e9
        for c in self.items:
            if c["n"] < 3 or now < c["off"] or bad(c["x"], c["y"]):
                continue
            d = math.hypot(c["x"] - me[0], c["y"] - me[1]) / w
            e = min((math.hypot(c["x"] - q[0], c["y"] - q[1]) / w for q in enemies), default=9.0)
            if e < 0.07 and d > 0.12:                    # враг уже стоит на нём
                continue
            heap = sum(1 for q in self.items if q is not c and math.hypot(c["x"] - q["x"], c["y"] - q["y"]) / w < 0.10)
            s = d - 0.03 * min(heap, 4) - (0.06 if c is self.cur else 0.0)      # куча кубиков лучше одного; не мечемся
            if s < bs:
                best, bs = c, s
        self.cur = best
        return best

    def approach(self, d, now):
        """Идём к текущему кубику, до него d. Не становимся ближе - он за стеной: бросаем на 10 с. -> идти ли дальше"""
        c = self.cur
        if now - c.get("go_t", -9) > 0.5 or d < c["go_d"] - 0.01:      # начали заново или приблизились
            c["go_d"], c["go_best"] = d, now
        c["go_t"] = now
        if now - c["go_best"] > (1.5 if d < 0.12 else 3.5):
            self.skip_current(now)
            return False
        return True

    def skip_current(self, now):
        """До кубика не дойти - пока забудем о нём."""
        if self.cur is not None:
            self.cur["off"] = now + 10.0
            self.cur = None
