"""Зрение преград: что на экране пол/кусты (можно идти), а что стены, вода, ящики-стены.

Идея: под ногами своего бойца всегда пол. Берём цвета в кольце вокруг ног (k-means),
это и есть «пол этой карты»; всё заметно другого цвета - преграда. Кусты (зелёные)
проходимы и пули не держат. Модель пола обновляется раз в секунду и только если
вокруг нас не вспышка/эффект (иначе пол «перекрасится» в цвет взрыва).

Даёт три вещи:
  * free(угол)   - сколько можно пройти в эту сторону до преграды;
  * heading(...) - курс к цели в обход видимых преград;
  * los(a, b)    - есть ли прямая видимость (не стреляем в стену).
"""
import math
import time

import cv2
import numpy as np

SW = 320                      # ширина рабочей картинки


class ObstacleMap:
    def __init__(self):
        self.floor = None         # центры цветов пола (Lab)
        self.floor_t = -1e9
        self.walk = None          # маска проходимости на картинке SW
        self.s = 1.0
        self.prev_ang = None
        self.side = 0             # сторона обхода, которую держим (не дёргаемся влево-вправо)
        self.side_until = 0.0
        self.side_since = 0.0

    # ---------- построение маски ----------
    def update(self, img, me_xy, boxes, now, hud_top=0.13, gas=None):
        h, w = img.shape[:2]
        s = SW / w
        self.s, self.w = s, w
        sm = cv2.resize(img, (SW, int(h * s)), interpolation=cv2.INTER_AREA)
        sm = cv2.GaussianBlur(sm, (3, 3), 0)
        lab = cv2.cvtColor(sm, cv2.COLOR_BGR2LAB).astype(np.float32)
        H, W = lab.shape[:2]
        mx, my = me_xy[0] * s, me_xy[1] * s

        if now - self.floor_t > 1.0:
            yy, xx = np.mgrid[0:H, 0:W]
            r = np.hypot(xx - mx, (yy - my) * 1.3)
            ring = (r > 0.035 * W) & (r < 0.10 * W)
            for (x1, y1, x2, y2) in boxes:
                ring[int(y1 * s):int(y2 * s) + 1, int(x1 * s):int(x2 * s) + 1] = False
            gas_ok = gas is not None and gas.shape == ring.shape
            if gas_ok:
                # пол в газе другого цвета - по нему пол не учим, иначе чистый пол покажется стеной
                g_ring = ring & (gas > 0)
                ring &= gas == 0
                if g_ring.sum() > ring.sum():
                    ring[:] = False
            samples = lab[ring]
            if len(samples) > 60:
                if len(samples) > 600:
                    samples = samples[np.random.choice(len(samples), 600, replace=False)]
                crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 15, 1.0)
                _, labels, centers = cv2.kmeans(samples, 4, None, crit, 1, cv2.KMEANS_PP_CENTERS)
                counts = np.bincount(labels.ravel(), minlength=4) / len(samples)
                new_floor = centers[counts > 0.12]
                if self.floor is None:
                    self.floor = new_floor
                else:
                    # вокруг нас вспышка/эффект? Тогда старый пол не трогаем
                    d_old = np.min(np.linalg.norm(samples[:, None, :] - self.floor[None], axis=2), axis=1)
                    if (d_old < 18).mean() > 0.35:
                        self.floor = new_floor
                self.floor_t = now

        if self.floor is None:
            self.walk = None
            return None
        d = np.min(np.linalg.norm(lab[:, :, None, :] - self.floor[None, None], axis=3), axis=2)
        walk = d < 18
        hsv = cv2.cvtColor(sm, cv2.COLOR_BGR2HSV)
        walk |= cv2.inRange(hsv, (35, 90, 40), (85, 255, 170)) > 0          # кусты
        if gas is not None and gas.shape == walk.shape:
            walk |= cv2.dilate(gas, np.ones((5, 5), np.uint8)) > 0           # в газе стен не видно - не выдумываем
        walk[: int(H * hud_top)] = True                                      # интерфейс сверху
        walk[int(H * 0.72):, : int(W * 0.18)] = True                         # джойстик слева
        walk[int(H * 0.62):, int(W * 0.68):] = True                          # кнопки справа
        for (x1, y1, x2, y2) in boxes:                                       # бойцы - не стены
            walk[int(y1 * s):int(y2 * s) + 1, int(x1 * s):int(x2 * s) + 1] = True
        walk = cv2.morphologyEx(walk.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        walk = cv2.morphologyEx(walk, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)) > 0
        # проверка здравого смысла: вокруг нас и на экране в целом пола должно быть много.
        # Если нет - модель пола сбита (вспышка, другая карта) - честно говорим «не знаю».
        yy, xx = np.mgrid[0:H, 0:W]
        near = np.hypot(xx - mx, yy - my) < 0.10 * W
        if walk[near].mean() < 0.45 or walk.mean() < 0.35:
            self.walk = None
            if walk.mean() < 0.2:
                self.floor_t = -1e9          # пол явно не тот - пересчитать при первой возможности
            return None
        self.walk = walk
        return walk

    # ---------- запросы ----------
    def _is_wall(self, x, y):
        H, W = self.walk.shape
        xi, yi = int(x), int(y)
        if xi < 0 or yi < 0 or xi >= W or yi >= H:
            return False                   # за краем экрана не знаем - считаем свободным
        return not self.walk[yi, xi]

    def free(self, me_xy, ang, max_dist):
        """Сколько (доли ширины) можно пройти от себя в направлении ang. Луч «толстый» -
        боец не точка, поэтому проверяем три параллельных луча."""
        if self.walk is None:
            return max_dist
        s, W = self.s, self.walk.shape[1]
        x0, y0 = me_xy[0] * s, me_xy[1] * s
        c, si = math.cos(ang), math.sin(ang)
        px, py = -si, c
        steps = int(max_dist * W)
        for i in range(3, steps):              # первые пиксели - сам боец
            for off in (-2.5, 0.0, 2.5):
                if self._is_wall(x0 + c * i + px * off, y0 + si * i + py * off):
                    return i / W
        return max_dist

    def los(self, a, b):
        """Прямая видимость от a до b (экранные координаты). Кусты не мешают."""
        if self.walk is None:
            return True
        s = self.s
        x0, y0, x1, y1 = a[0] * s, a[1] * s, b[0] * s, b[1] * s
        n = int(max(abs(x1 - x0), abs(y1 - y0)))
        if n < 6:
            return True
        walls = sum(self._is_wall(x0 + (x1 - x0) * t / n, y0 + (y1 - y0) * t / n) for t in range(3, n - 2))
        return walls / max(1, n - 5) < 0.2

    def heading(self, me_xy, goal_ang, goal_dist, look=0.20, now=None):
        """Курс к цели в обход видимых преград (упрощённое «векторное поле»).
        Прямо свободно - идём прямо. Нет - выбираем ближайшее к цели свободное направление.
        Сторону обхода (слева/справа от стены) держим ~1.5 с: раньше она менялась каждый кадр,
        и боец топтался у стены туда-сюда."""
        now = time.time() if now is None else now
        if self.walk is None:
            return goal_ang, False
        need = min(goal_dist, 0.06)
        if self.free(me_xy, goal_ang, need + 0.01) >= need:
            self.prev_ang = goal_ang
            if now > self.side_until - 1.0:      # прямо свободно уже какое-то время - обход закончен
                self.side = 0
            return goal_ang, False
        committed = self.side and now < self.side_until
        best, best_sc, best_sd = goal_ang, -9.0, 0
        for k in range(32):
            a = goal_ang + (k - 16) * math.pi / 16
            fr = self.free(me_xy, a, look)
            if fr < 0.04:
                continue
            diff = (a - goal_ang + math.pi) % (2 * math.pi) - math.pi
            sd = 0 if abs(diff) < 1e-6 else (1 if diff > 0 else -1)
            sc = math.cos(diff) + 0.6 * fr / look
            if self.prev_ang is not None and abs((a - self.prev_ang + math.pi) % (2 * math.pi) - math.pi) < math.radians(25):
                sc += 0.25
            if committed and sd == -self.side:
                # другая сторона - только если на нашей совсем глухо (или обходим уже очень долго)
                sc -= 2.5 if now - self.side_since < 6.0 else 0.9
            if sc > best_sc:
                best, best_sc, best_sd = a, sc, sd
        if best_sd:
            if best_sd != self.side:
                self.side = best_sd
                self.side_since = now
            self.side_until = now + 1.5
        self.prev_ang = best
        return best, True

    def overlay(self, vis):
        """Подкрашиваем преграды на предпросмотре (vis - уменьшенная картинка)."""
        if self.walk is None:
            return vis
        m = cv2.resize((~self.walk).astype(np.uint8), (vis.shape[1], vis.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
        vis[m] = (vis[m] * 0.6 + np.array([0, 0, 160]) * 0.4).astype(np.uint8)
        return vis
