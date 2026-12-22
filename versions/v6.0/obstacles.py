"""Зрение преград: что на экране пол/кусты (можно идти), а что стены, вода, ящики-стены.

Идея: под ногами своего бойца всегда пол. Берём цвета в кольце вокруг ног (k-means),
это и есть «пол этой карты»; всё заметно другого цвета - преграда. Кусты (зелёные)
проходимы и пули не держат. Модель пола обновляется раз в секунду и только если
вокруг нас не вспышка/эффект (иначе пол «перекрасится» в цвет взрыва).
v5.6: когда стена рядом, её цвет тоже попадает в «пол», и бот переставал видеть все такие стены.
Теперь учимся на опыте: выстрелы не долетели до ящика или упёрлись при ходьбе (blame) -> цвет того, что
было на пути, - стена до конца матча; а цвет, по которому мы ХОДИЛИ (след бойца на экране), - точно пол.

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
        self.sure = np.zeros((0, 3), np.float32)     # цвета, по которым ходили (точно пол)
        self.walls = []           # [цвет, голоса] - цвета преград, которые нас остановили
        self.lab = self.ok = None # последняя картинка (для blame)
        self.bush = None          # маска кустов
        self.walk = None          # маска проходимости на картинке SW
        self.s = 1.0
        self.prev_ang = None
        self.side = 0             # сторона обхода, которую держим (не дёргаемся влево-вправо)
        self.side_until = 0.0
        self.side_since = 0.0

    def reset(self):
        """Новый матч - другая карта: цвета пола учим заново."""
        self.floor, self.floor_t, self.walk, self.side = None, -1e9, None, 0
        self.sure, self.walls, self.lab = np.zeros((0, 3), np.float32), [], None

    def _banned(self, c):
        return any(v >= 2 and np.linalg.norm(c - wc) < 12 for wc, v in self.walls)

    def _apply(self, centers):
        """Пол = точно пол + цвета вокруг нас, кроме известных цветов стен."""
        keep = [c for c in centers if not self._banned(c)]
        f = np.array(keep, np.float32).reshape(-1, 3)
        f = np.vstack([self.sure, f]) if len(self.sure) else f
        if len(f):
            self.floor = f

    def blame(self, a, b, votes):
        """Между точками экрана a и b что-то не пропустило нас (или пули). Чей это цвет? votes: 2 - верим
        сразу (выстрелы), 1 - нужно два раза (упёрлись). -> True, если узнали новый цвет стены."""
        if self.lab is None or self.floor is None or not len(self.sure):
            return False                  # пока не знаем точно, что такое пол, никого не обвиняем
        H, W = self.ok.shape
        n = max(4, int(math.hypot(b[0] - a[0], b[1] - a[1]) * self.s))
        pts = []
        for k in range(n + 1):
            x, y = int((a[0] + (b[0] - a[0]) * k / n) * self.s), int((a[1] + (b[1] - a[1]) * k / n) * self.s)
            if 1 <= x < W - 1 and 1 <= y < H - 1 and self.ok[y, x]:
                pts.append(self.lab[y - 1:y + 2, x - 1:x + 2].reshape(-1, 3).mean(axis=0))
        if len(pts) < 4:
            return False
        pts = np.array(pts, np.float32)
        sus = pts[self._dist(pts, self.sure) > 9]            # по остальным цветам мы ходили
        if len(sus) < max(3, 0.12 * len(pts)):
            return False
        # самый частый цвет среди подозрительных
        close = np.linalg.norm(sus[:, None] - sus[None], axis=2) < 9
        i = int(close.sum(axis=1).argmax())
        c = sus[close[i]].mean(axis=0)
        for w in self.walls:
            if np.linalg.norm(w[0] - c) < 12:
                was = w[1]
                w[1] += votes
                new = was < 2 <= w[1]
                break
        else:
            self.walls = self.walls[-11:] + [[c, votes]]
            new = votes >= 2
        if new:
            self._apply(self.floor[len(self.sure):])
        return new

    @staticmethod
    def _dist(a, centers):
        return np.min(np.linalg.norm(a[:, None, :] - centers[None], axis=2), axis=1)

    def _learn(self, samples, lab, ok, me, trail, now):
        """samples - цвета вокруг ног, trail - точки экрана, где мы недавно шли (там точно пол)."""
        H, W = ok.shape
        walked = []
        for x, y in trail or ():
            x, y = int(x * self.s), int(y * self.s)
            if 2 <= x < W - 2 and 2 <= y < H - 2 and math.hypot(x - me[0], y - me[1]) > 0.045 * W and ok[y, x]:
                walked.append(lab[y - 1:y + 2, x - 1:x + 2].reshape(-1, 3))
        if len(walked) >= 4:
            walked = np.concatenate(walked)
            crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 15, 1.0)
            _, lb, cc = cv2.kmeans(walked, min(3, len(walked)), None, crit, 1, cv2.KMEANS_PP_CENTERS)
            sh = np.bincount(lb.ravel(), minlength=len(cc)) / len(walked)
            for c, q in zip(cc, sh):
                if q < 0.25:                              # край стены рядом со следом - не считаем
                    continue
                if not len(self.sure) or self._dist(c[None], self.sure)[0] > 6:
                    self.sure = np.vstack([self.sure, c[None]])[-10:]
                self.walls = [w for w in self.walls if np.linalg.norm(w[0] - c) >= 8]   # ходим по нему - не стена
        crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 15, 1.0)
        _, labels, centers = cv2.kmeans(samples, 4, None, crit, 1, cv2.KMEANS_PP_CENTERS)
        share = np.bincount(labels.ravel(), minlength=4) / len(samples)
        # вокруг нас вспышка/эффект? Тогда старый пол не трогаем
        if self.floor is None or (self._dist(samples, self.floor) < 18).mean() > 0.35:
            self._apply(centers[share > 0.12])

    # ---------- построение маски ----------
    def update(self, img, me_xy, boxes, now, hud_top=0.13, gas=None, trail=None):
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
                ok = np.ones((H, W), bool) if not gas_ok else gas == 0
                for (x1, y1, x2, y2) in boxes:
                    ok[int(max(0, y1 * s)):int(y2 * s) + 1, int(max(0, x1 * s)):int(x2 * s) + 1] = False
                self._learn(samples, lab, ok, (mx, my), trail, now)
                self.lab, self.ok = lab, ok
                self.floor_t = now

        if self.floor is None:
            self.walk = None
            return None
        d = np.min(np.linalg.norm(lab[:, :, None, :] - self.floor[None, None], axis=3), axis=2)
        walk = d < 18
        bad = [w[0] for w in self.walls if w[1] >= 2]
        if bad:                                          # ближе к цвету известной стены, чем к полу
            dw = np.min(np.linalg.norm(lab[:, :, None, :] - np.array(bad, np.float32)[None, None], axis=3), axis=2)
            walk &= ~((dw < 14) & (dw < d))
        hsv = cv2.cvtColor(sm, cv2.COLOR_BGR2HSV)
        bush = cv2.inRange(hsv, (35, 90, 40), (85, 255, 170))                # кусты
        self.bush = cv2.morphologyEx(bush, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)) > 0
        self.bush[:int(H * hud_top)] = False
        walk |= bush > 0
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

    # ---------- кусты и карта для командира ----------
    def in_bush(self, p):
        """Стоим в кустах? (вокруг ног много зелени)"""
        if self.bush is None:
            return False
        H, W = self.bush.shape
        x, y, r = int(p[0] * self.s), int(p[1] * self.s), int(0.022 * W)
        a = self.bush[max(0, y - r):y + r, max(0, x - r):x + r]
        return a.size > 0 and float(a.mean()) > 0.45

    def nearest_bush(self, p, bad):
        """Ближайшее место, где можно спрятаться (экранные координаты) или None. bad(x, y) - туда нельзя (газ)."""
        if self.bush is None:
            return None
        H, W = self.bush.shape
        n = max(3, int(0.045 * W))                       # куст должен быть не меньше бойца
        full = cv2.boxFilter(self.bush.astype(np.float32), -1, (n, n)) > 0.8
        full[int(H * 0.72):, :int(W * 0.18)] = False       # джойстик и кнопки - не кусты
        full[int(H * 0.62):, int(W * 0.68):] = False
        ys, xs = np.nonzero(full[::3, ::3])
        if not len(xs):
            return None
        xs, ys = xs * 3 / self.s, ys * 3 / self.s
        d = np.hypot(xs - p[0], ys - p[1])
        for i in np.argsort(d)[:60:6]:
            if d[i] / self.w < 0.35 and not bad(xs[i], ys[i]):
                return float(xs[i]), float(ys[i])
        return None

    def ascii(self, gas, things, cols=32):
        """Карта боя буквами: . пол, # стена, " кусты, ~ газ, M мы, E враг, A союзник, B ящик."""
        if self.bush is None:
            return []
        H, W = self.bush.shape
        c = W / cols
        rows = int(H / c)
        out = []
        for r in range(rows):
            line = ""
            for q in range(cols):
                y1, y2, x1, x2 = int(r * c), int((r + 1) * c), int(q * c), int((q + 1) * c)
                if gas is not None and gas.shape == self.bush.shape and (gas[y1:y2, x1:x2] > 0).mean() > 0.3:
                    ch = "~"
                elif self.bush[y1:y2, x1:x2].mean() > 0.5:
                    ch = '"'
                elif self.walk is not None and self.walk[y1:y2, x1:x2].mean() < 0.5:
                    ch = "#"
                else:
                    ch = "."
                line += ch
            out.append(list(line))
        for ch, x, y in things:
            r, q = int(y * self.s / c), int(x * self.s / c)
            if 0 <= r < rows and 0 <= q < cols:
                out[r][q] = ch
        return ["".join(l) for l in out]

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
        vis[m] = (vis[m] * 0.55 + np.array([0, 0, 255]) * 0.45).astype(np.uint8)
        return vis
