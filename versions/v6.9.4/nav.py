"""Штурман: карта боя в памяти, маршрут по ней и плавный выбор клавиш (v6.2).

Раньше направление каждый кадр поправляли пять независимых «обходов» (видимые стены, упоры, газ, топтание,
случайная прогулка). Они спорили друг с другом, и боец крутился на месте. Теперь один порядок:
  1. карта: что видели (стены, газ, где ходили, куда упёрлись) копится в координатах карты и не забывается
     от одного мигнувшего кадра - луч прицела или вспышка стеной не становятся;
  2. цель: точка на карте, её держим, пока не дошли или она не стала плохой;
  3. маршрут A* в обход стен и газа;
  4. клавиши: одно из 8 направлений; меняем его, только когда новое заметно лучше.
Все экранные координаты - пиксели кадра, «мир» - пиксели кадра относительно начала матча.
"""
import heapq
import math

import cv2
import numpy as np

SW = 320                    # ширина рабочей картинки (как в obstacles.py)
CELL = 5                    # клетка карты в пикселях рабочей картинки: 1/64 ширины кадра, ~0.4 блока игры
N = 480                     # клеток в стороне карты
TILE = (0.0396, 0.0344)     # блок игры в долях ширины кадра: по горизонтали и по вертикали (камера наклонена)
DIRS = [(math.cos(i * math.pi / 4), math.sin(i * math.pi / 4)) for i in range(8)]
KEYS = [{"d"}, {"d", "s"}, {"s"}, {"a", "s"}, {"a"}, {"a", "w"}, {"w"}, {"d", "w"}]
WALL, GAS = 30.0, 9.0       # во сколько раз клетка стены / газа дороже пола
_NB = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
       (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]


def adiff(a, b):
    return abs((a - b + math.pi) % (2 * math.pi) - math.pi)


class Nav:
    def __init__(self, w):
        self.w = w
        self.k = w / SW                          # пикселей кадра в пикселе рабочей картинки
        self.reset()

    def reset(self):
        self.cam = [0.0, 0.0]                    # мировые координаты левого верхнего угла экрана
        self.wall = np.zeros((N, N), np.float32)     # > 1 - стена, < 0 - точно пол
        self.gas = np.zeros((N, N), np.float32)      # > 1 - газ (он только наступает, поэтому помним)
        self.gas_goal, self.gas_goal_t = None, 0.0        # выход из газа, который выбрали: (мир x, y, когда)
        self.solid = np.zeros((N, N), np.float32)    # то же, но только то, что держит пули (без воды) - для прицельной стрельбы
        self.bump = np.zeros((N, N), np.float64)     # до какого времени клетка «сюда упёрлись»
        self.bump_n = np.zeros((N, N), np.float32)   # сколько раз сюда упирались: чем больше, тем вернее, что стена
        self.seen = np.zeros((N, N), np.float32)     # когда проходили рядом (0 - никогда)
        self.path, self.path_goal, self.path_t, self.path_kind = [], None, -1e9, None
        self.cost = None
        self.cost_t = -1e9
        self.dir, self.dir_t = None, -1e9            # какое направление нажато и с какого времени
        self.want, self.want_t = None, -1e9
        self.goal, self.goal_t, self.goal_best, self.goal_best_t = None, -1e9, 0.0, 0.0      # куда гуляем
        self.hits = []                               # когда упирались
        self.me = (0.0, 0.0)                         # где мы (мир)
        self.boxes = []                              # [мир x, мир y, когда видели, сколько кадров не видим]
        self.flee_goal, self.flee_t = None, -1e9
        self.bad_goals = []                          # [мир x, мир y, до какого времени] - туда не дошли

    # ---------- координаты ----------
    def shift(self, cdx, cdy):
        self.cam[0] -= cdx
        self.cam[1] -= cdy

    def world(self, p):
        return p[0] + self.cam[0], p[1] + self.cam[1]

    def screen(self, p):
        return p[0] - self.cam[0], p[1] - self.cam[1]

    def cell(self, wx, wy):
        c = CELL * self.k
        return (min(N - 1, max(0, int(math.floor(wx / c)) + N // 2)),
                min(N - 1, max(0, int(math.floor(wy / c)) + N // 2)))

    def center(self, i, j):
        c = CELL * self.k
        return (i - N // 2 + 0.5) * c, (j - N // 2 + 0.5) * c

    # ---------- карта ----------
    def _block(self, m, ox, oy):
        """Маска кадра -> доля в каждой клетке карты (с учётом того, что клетки не совпадают с экраном)."""
        H, W = m.shape
        bw, bh = (W + CELL + CELL - 1) // CELL, (H + CELL + CELL - 1) // CELL
        buf = np.zeros((bh * CELL, bw * CELL), np.float32)
        buf[oy:oy + H, ox:ox + W] = m
        return cv2.resize(buf, (bw, bh), interpolation=cv2.INTER_AREA)

    def observe(self, walk, known, gas, feet, now, mes=True, solid=None):
        """walk - где пол (или None, если не разобрали), known - где картинке можно верить, gas - маска газа."""
        ref = known if known is not None else gas
        if ref is not None:
            x0, y0 = int(math.floor(self.cam[0] / self.k)), int(math.floor(self.cam[1] / self.k))
            ci, cj = x0 // CELL + N // 2, y0 // CELL + N // 2
            ox, oy = x0 % CELL, y0 % CELL

            def put(layer, frac, kn, up, down, lo, hi, t_up, t_dn):
                bh, bw = frac.shape
                i0, j0 = max(0, ci), max(0, cj)
                i1, j1 = min(N, ci + bw), min(N, cj + bh)
                if i1 <= i0 or j1 <= j0:
                    return
                f, q = frac[j0 - cj:j1 - cj, i0 - ci:i1 - ci], kn[j0 - cj:j1 - cj, i0 - ci:i1 - ci]
                L = layer[j0:j1, i0:i1]
                f = f / np.maximum(q, 1e-3)
                L += np.where(q < 0.6, 0.0, np.where(f > t_up, up, np.where(f < t_dn, -down, 0.0)))
                np.clip(L, lo, hi, out=L)
            if known is not None:
                kn = self._block(known.astype(np.float32), ox, oy)
                if walk is not None:
                    put(self.wall, self._block((~walk & known).astype(np.float32), ox, oy), kn, 0.35, 0.3, -3.0, 4.0, 0.5, 0.25)
                if solid is not None:
                    put(self.solid, self._block((solid & known).astype(np.float32), ox, oy), kn, 0.35, 0.3, -3.0, 4.0, 0.5, 0.25)
            if gas is not None:
                H, W = gas.shape
                kg = np.zeros((H, W), np.float32)
                kg[int(H * 0.14):] = 1.0
                r = int(0.065 * W)                       # вокруг себя газ не ищем - значит, и «чисто» не говорим
                cv2.circle(kg, (int(feet[0] / self.k), int(feet[1] / self.k)), r, 0, -1)
                put(self.gas, self._block((gas > 0).astype(np.float32) * kg, ox, oy), self._block(kg, ox, oy),
                    0.5, 0.12, 0.0, 6.0, 0.4, 0.1)
        self.me = self.world(feet)
        if mes:                                          # где стоим - там точно пол
            i, j = self.cell(*self.world(feet))
            self.wall[j, i] = -3.0
            self.bump[j, i] = 0.0
            self.seen[max(0, j - 5):j + 6, max(0, i - 5):i + 6] = now % 1e6

    def shot_wall(self, a, b):
        """Помним ли стену на линии выстрела от a до b (экран): True - стена, False - там точно пол, None - ещё не знаем.
        Память нужна, потому что бойцы и ящики закрывают собой стены, а вспышки и снаряды на миг сами похожи на стены."""
        w, (ax, ay), (bx, by) = self.w, self.world(a), self.world(b)
        n = math.hypot(bx - ax, by - ay)
        t = TILE[0] * w
        if n < 1.2 * t:
            return False
        ux, uy, c, hits, floor = (bx - ax) / n, (by - ay) / n, CELL * self.k, 0, []
        ks = np.arange(0.3 * t, n - 0.45 * t, 0.08 * t)
        for off in (-0.22 * t, 0.0, 0.22 * t):
            i = np.clip(np.floor((ax + ux * ks - uy * off) / c).astype(int) + N // 2, 0, N - 1)
            j = np.clip(np.floor((ay + uy * ks + ux * off) / c).astype(int) + N // 2, 0, N - 1)
            floor.append(float((self.solid[j, i] < -1.0).mean()))
            line = self.solid[j, i] > 1.0
            edge = np.flatnonzero(np.diff(np.concatenate(([0], line.view(np.int8), [0]))))
            hits += len(edge) > 0 and (edge[1::2] - edge[::2]).max() >= 4
        return True if hits >= 2 else False if min(floor) > 0.85 else None

    def see_boxes(self, pts, now, hidden):
        """Ящики запоминаем: когда вокруг пусто, идём к ближайшему, а не куда глаза глядят.
        hidden(x, y) - это место экрана сейчас не видно (или край)."""
        r = 0.05 * self.w
        ws = [self.world(p) for p in pts]
        for b in self.boxes:
            b[3] += 1
        for q in ws:
            m = min(self.boxes, key=lambda b: math.hypot(b[0] - q[0], b[1] - q[1]), default=None)
            if m is not None and math.hypot(m[0] - q[0], m[1] - q[1]) < r:
                m[0], m[1], m[2], m[3] = q[0], q[1], now, 0
            else:
                self.boxes.append([q[0], q[1], now, 0])
        keep = []
        for b in self.boxes:
            if hidden(*self.screen(b)):
                b[3] = 0
            elif math.hypot(b[0] - self.me[0], b[1] - self.me[1]) < 0.06 * self.w:
                b[3] -= 0.6                              # закрыт нами самими - не спешим считать его сломанным
            i, j = self.cell(b[0], b[1])
            if b[3] < 12 and self.gas[j, i] < 1:         # на экране, но 12 кадров не видим - сломан
                keep.append(b)
        self.boxes = keep[-30:]

    def forget_box(self, p):
        """Ящик у точки экрана p сломан."""
        q = self.world(p)
        self.boxes = [b for b in self.boxes if math.hypot(b[0] - q[0], b[1] - q[1]) > 0.05 * self.w]

    def hit_wall(self, feet, now, hold=20.0):
        """Нажимаем, а не двигаемся: прямо перед нами преграда, даже если глаза её не видят."""
        if self.dir is None:
            return
        c = CELL * self.k
        dx, dy = DIRS[self.dir]
        x, y = self.world(feet)
        me = self.cell(x, y)
        # упираемся снова и снова - стена широкая: каждый раз считаем её шире, а не щупаем по клетке
        self.hits = [t for t in self.hits if now - t < 4.0] + [now]
        n = min(5, len(self.hits))
        done = set()
        for f in (1.7, 2.5):
            for s in [0.9 * q for q in range(-n, n + 1)]:
                i, j = self.cell(x + (dx * f - dy * s) * c, y + (dy * f + dx * s) * c)
                if (i, j) != me and (i, j) not in done:
                    done.add((i, j))
                    if self.bump[j, i] <= now:
                        self.bump_n[j, i] = 0.0
                    self.bump_n[j, i] += 1.0 if abs(s) < 1 else 0.25         # по бокам - только догадка
                    self.bump[j, i] = now + hold
        self.path_t = self.cost_t = -1e9
        self.dir_t = -1e9                                # направление можно сменить сразу

    def _costs(self, now):
        """Цена каждой клетки: пол 1, рядом со стеной дороже (не тереться об углы), стены и газ - очень дорого."""
        if self.cost is not None and now - self.cost_t < 0.12:
            return self.cost
        wall = ((self.wall > 1.0) | (self.bump > now)).astype(np.uint8)
        # одиночная клетка без соседей - мусор зрения (но не упор)
        nb = cv2.boxFilter(wall.astype(np.float32), -1, (3, 3), normalize=False)
        wall[(nb < 2) & (self.bump <= now)] = 0
        gas = (self.gas > 1.0).astype(np.uint8)
        c = np.ones((N, N), np.float32)
        c += 0.8 * cv2.dilate(wall, np.ones((5, 5), np.uint8))
        c += 2.5 * cv2.dilate(wall, np.ones((3, 3), np.uint8))
        if gas.any():
            d = cv2.distanceTransform(1 - gas, cv2.DIST_L2, 3)
            c += 3.0 * np.clip((8.0 - d) / 8.0, 0, 1)
            self.gas_d = d
        else:
            self.gas_d = None
        c[gas > 0] += GAS
        for b in self.boxes:                             # сквозь ящик не пройти, пока цел
            i, j = self.cell(b[0], b[1])
            c[j - 1:j + 2, i - 1:i + 2] = np.maximum(c[j - 1:j + 2, i - 1:i + 2], 0.5 * WALL)
        c[wall > 0] = WALL
        b = self.bump > now
        # упёрлись со всех сторон - пробуем там, где пробовали меньше, а не давим в одно место
        c[b] = 2 * WALL * np.minimum(6.0, 0.5 + self.bump_n[b])
        self.cost, self.cost_t, self.wall_m = c, now, wall
        return c

    def is_wall(self, wx, wy):
        i, j = self.cell(wx, wy)
        return self.cost is not None and self.cost[j, i] >= WALL

    def gas_near(self, p):
        """Сколько до известного газа от точки экрана (доли ширины); 9 - газа не знаем."""
        if self.cost is None or self.gas_d is None:
            return 9.0
        i, j = self.cell(*self.world(p))
        return float(self.gas_d[j, i]) * CELL / SW

    # ---------- маршрут ----------
    def _astar(self, a, b, done=None, limit=3500, reach=1.5, keep=()):
        """Путь по клеткам от a к b (или до первой клетки, где done(i, j)). -> (клетки, дошли ли)"""
        C = self.cost
        R = 62
        i0, j0 = max(0, a[0] - R), max(0, a[1] - R)
        sub = C[j0:a[1] + R, i0:a[0] + R]
        hh, ww = sub.shape
        cost = sub.tolist()
        done_ = set()
        sx, sy = a[0] - i0, a[1] - j0
        for i, j in keep:                                # прежний маршрут чуть дешевле: не мечемся между двумя равными
            for u, v in ((i, j), (i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                u, v = u - i0, v - j0
                if 0 <= u < ww and 0 <= v < hh and cost[v][u] < 6 and (u, v) not in done_:
                    done_.add((u, v))
                    cost[v][u] *= 0.65
        if b is not None:
            gx, gy = min(ww - 1, max(0, b[0] - i0)), min(hh - 1, max(0, b[1] - j0))
            if (gx, gy) != (b[0] - i0, b[1] - j0):
                reach = 2.5
            h = lambda x, y: math.hypot(gx - x, gy - y)
        else:
            h = lambda x, y: 0.0
        g = {(sx, sy): 0.0}
        par = {}
        q = [(h(sx, sy), sx, sy)]
        shut = set()
        best, best_h = (sx, sy), 1e18
        n = 0
        while q:
            f, x, y = heapq.heappop(q)
            if (x, y) in shut:
                continue
            shut.add((x, y))
            n += 1
            gg = g[(x, y)]
            if b is not None:
                hv = h(x, y)
                if hv + 0.02 * gg < best_h:
                    best, best_h = (x, y), hv + 0.02 * gg
                if hv <= reach:
                    best = (x, y)
                    break
            elif done(x + i0, y + j0):
                best = (x, y)
                best_h = 0
                break
            if n > limit:
                break
            for dx, dy, m in _NB:
                u, v = x + dx, y + dy
                if 0 <= u < ww and 0 <= v < hh and (u, v) not in shut:
                    c = cost[v][u]
                    if dx and dy:                        # угол стены по диагонали не срезаем
                        c = max(c, 0.8 * cost[y][u], 0.8 * cost[v][x])
                    ng = gg + m * c
                    if ng < g.get((u, v), 1e18):
                        g[(u, v)] = ng
                        par[(u, v)] = (x, y)
                        heapq.heappush(q, (ng + h(u, v), u, v))
        ok = b is None and best_h == 0 or b is not None and h(*best) <= reach
        out = [best]
        while out[-1] in par:
            out.append(par[out[-1]])
        out.reverse()
        return [(x + i0, y + j0) for x, y in out], ok, g.get(best, 0.0)

    def _clear(self, p, q, lim=3.0):
        """Можно ли идти от p до q (мир) по прямой: на пути нет дорогих клеток."""
        d = math.hypot(q[0] - p[0], q[1] - p[1])
        n = max(2, int(d / (CELL * self.k) * 2))
        for t in range(2, n + 1):
            i, j = self.cell(p[0] + (q[0] - p[0]) * t / n, p[1] + (q[1] - p[1]) * t / n)
            if self.cost[j, i] > lim:
                return False
        return True

    def route(self, feet, goal, now, done=None, kind=None):
        """Направление (радианы) к точке экрана goal в обход стен и газа. goal None + done - до первой подходящей клетки."""
        self._costs(now)
        me = self.world(feet)
        a = self.cell(*me)
        gw = self.world(goal) if goal is not None else None
        c = CELL * self.k
        old = self.path_goal
        moved = kind != self.path_kind or (gw is None) != (old is None) or \
            (gw is not None and math.hypot(gw[0] - old[0], gw[1] - old[1]) > max(1.5 * c, 0.12 * math.hypot(gw[0] - me[0], gw[1] - me[1])))
        if moved or now - self.path_t > 0.4 or not self.path:
            same = kind == self.path_kind and now - self.path_t < 1.5
            cells, ok, total = self._astar(a, self.cell(*gw) if gw else None, done,
                                           keep=[self.cell(*p) for p in self.path] if same else ())
            self.path = [self.center(*p) for p in cells[1:]]
            if gw is not None and ok:
                self.path.append(gw)
            self.path_goal, self.path_t, self.path_ok, self.path_cost, self.path_kind = gw, now, ok, total, kind
        if not self.path:
            return math.atan2(gw[1] - me[1], gw[0] - me[0]) if gw else None
        # ближайшая к нам точка пути, дальше - самая дальняя, до которой можно идти по прямой
        k0 = min(range(len(self.path)), key=lambda q: math.hypot(self.path[q][0] - me[0], self.path[q][1] - me[1]))
        best = min(k0 + 1, len(self.path) - 1)
        k = best
        while k < len(self.path) and math.hypot(self.path[k][0] - me[0], self.path[k][1] - me[1]) < 0.22 * self.w:
            if self._clear(me, self.path[k]):
                best = k
            elif k > best + 6:
                break
            k += 1
        t = self.path[best]
        if math.hypot(t[0] - me[0], t[1] - me[1]) < 0.3 * c:
            t = self.path[-1]
        return math.atan2(t[1] - me[1], t[0] - me[0])

    # ---------- клавиши ----------
    def ahead(self, feet, d, cells=2.4):
        """Насколько плохо идти в направлении d (0..7) ближайшие ~1 блок: 0 - чисто, 1 - газ, 3 - стена."""
        if self.cost is None:
            return 0.0
        c = CELL * self.k
        x, y = self.world(feet)
        dx, dy = DIRS[d]
        me = self.cell(x, y)
        worst = 0.0
        f = 1.0
        while f <= cells:
            i, j = self.cell(x + dx * f * c, y + dy * f * c)
            if (i, j) != me:
                v = self.cost[j, i]
                if v >= WALL:
                    worst = max(worst, 3.0 - 0.5 * f + (min(3.0, 0.5 * float(self.bump_n[j, i])) if v > WALL else 0.0))
                elif self.gas[j, i] > 1.0 and self.gas[me[1], me[0]] <= 1.0:
                    worst = max(worst, 1.0)
            f += 0.7
        return worst

    def press(self, ang, feet, now, hurry=False):
        """Угол -> набор клавиш. Держим нажатое направление, пока новое не станет заметно лучше:
        маленькая поправка ждёт 0.3 с, разворот должен быть нужен несколько кадров подряд."""
        if ang is None:
            self.dir, self.want = None, None
            return set()
        self._costs(now)                 # в драке идём без маршрута, но стены и упоры должны быть свежими
        def value(i):
            return math.cos(ang - i * math.pi / 4) - self.ahead(feet, i)
        sc = [value(i) for i in range(8)]
        best = max(range(8), key=lambda i: sc[i])
        if self.dir is None:
            self.dir, self.dir_t, self.want = best, now, None
            return KEYS[best]
        if best == self.dir:
            self.want = None
            return KEYS[self.dir]
        cur = self.dir
        blocked = self.ahead(feet, cur) > 0.9
        gain = sc[best] - sc[cur]
        if best != self.want:
            if self.want is None or min((best - self.want) % 8, (self.want - best) % 8) > 1:
                self.want_t = now
            self.want = best
        turn = min((best - cur) % 8, (cur - best) % 8)
        need = 0.12 if hurry else (0.16 if turn == 1 else 0.05)       # на сколько новое должно быть лучше
        hold = 0.0 if blocked else (0.1 if hurry else 0.3)            # сколько держим прежнее
        wait = 0.0 if blocked else (0.06 if hurry or turn < 3 else 0.2)  # сколько подряд хотим новое
        if gain > need and now - self.dir_t >= hold and now - self.want_t >= wait:
            self.dir, self.dir_t, self.want = best, now, None
        return KEYS[self.dir]

    # ---------- куда идти, когда целей не видно ----------
    def patrol(self, feet, now, bad=None, hint=None):
        """Точка экрана, к которой идём, пока вокруг пусто: запомненный ящик, подсказка командира или место,
        где ещё не были. Держим её, пока не дойдём (или 12 с, или пока к ней не удаётся приближаться)."""
        C = self._costs(now)
        me = self.world(feet)
        self.bad_goals = [b for b in self.bad_goals if now < b[2]]

        def awful(q, box=False):
            i, j = self.cell(q[0], q[1])
            if (C[j, i] >= GAS and not box) or (self.gas_d is not None and self.gas_d[j, i] < 7):
                return True
            return any(math.hypot(q[0] - b[0], q[1] - b[1]) < 0.10 * self.w for b in self.bad_goals)
        if self.goal is not None:
            d = math.hypot(self.goal[0] - me[0], self.goal[1] - me[1])
            if d < self.goal_best - 0.02 * self.w:
                self.goal_best, self.goal_best_t = d, now
            if d < 0.05 * self.w:
                self.goal = None
            elif now - self.goal_t > 12 or now - self.goal_best_t > 4.0:
                self.bad_goals.append([*self.goal, now + 15])
                self.goal = None
            elif awful(self.goal, self.goal_kind == "ящик") or (self.goal_kind == "ящик" and all(
                    math.hypot(b[0] - self.goal[0], b[1] - self.goal[1]) > 0.05 * self.w for b in self.boxes)):
                self.goal = None
        if hint is not None and (self.goal is None or self.goal_kind != "командир"):
            q = self.world(hint)
            if not awful(q) and math.hypot(q[0] - me[0], q[1] - me[1]) > 0.08 * self.w:
                self._set_goal(q, me, now, "командир")
        if self.goal is None:
            bx = [b for b in self.boxes if not awful(b, True) and math.hypot(b[0] - me[0], b[1] - me[1]) < 0.9 * self.w]
            if bx:
                b = min(bx, key=lambda b: math.hypot(b[0] - me[0], b[1] - me[1]))
                self._set_goal((b[0], b[1]), me, now, "ящик")
        if self.goal is None:
            head = self.dir * math.pi / 4 if self.dir is not None else getattr(self, "last_head", 0.0)
            tn = now % 1e6
            cand = []
            for r in (0.42, 0.30, 0.18):
                for i in range(16):
                    a = i * math.pi / 8
                    q = (me[0] + math.cos(a) * r * self.w, me[1] + math.sin(a) * r * self.w * 0.8)
                    if awful(q):
                        continue
                    ci, cj = self.cell(*q)
                    s = self.seen[cj, ci]
                    new = 1.0 if s <= 0 else min(1.0, (tn - s) / 60.0) if tn >= s else 1.0
                    gd = 1.0 if self.gas_d is None else min(1.0, self.gas_d[cj, ci] / 30.0)
                    near = C[max(0, cj - 3):cj + 4, max(0, ci - 3):ci + 4]
                    sc = 0.7 * math.cos(a - head) + 0.9 * new + 1.2 * gd + 0.8 * r / 0.42 - 0.8 * float((near >= WALL).mean())
                    cand.append((sc, q))
            cand.sort(key=lambda z: -z[0])
            pick = None
            for sc, q in cand[:4]:
                _, ok, total = self._astar(self.cell(*me), self.cell(*q), limit=2500)
                if ok and total < 3.5 * math.hypot(q[0] - me[0], q[1] - me[1]) / (CELL * self.k) + 20:
                    pick = q
                    break
            if pick is None and cand:
                pick = cand[0][1]
            if pick is None:                          # всё вокруг плохо - просто вперёд
                pick = (me[0] + math.cos(head) * 0.2 * self.w, me[1] + math.sin(head) * 0.2 * self.w)
            self._set_goal(pick, me, now, "разведка")
        if self.dir is not None:
            self.last_head = self.dir * math.pi / 4
        return self.screen(self.goal)

    def _set_goal(self, q, me, now, kind):
        self.goal, self.goal_t, self.goal_kind = (q[0], q[1]), now, kind
        self.goal_best, self.goal_best_t = math.hypot(q[0] - me[0], q[1] - me[1]), now

    def drop_goal(self, now, p=None):
        """К точке экрана p не подойти - какое-то время туда не ходим."""
        q = self.world(p) if p is not None else self.goal
        if q is not None:
            self.bad_goals.append([q[0], q[1], now + 15])
        self.goal = None

    def flee(self, feet, enemies, now, ally=None):
        """Точка, куда отступать: подальше от всех врагов, не в стену и не в газ. Держим её не меньше секунды."""
        C = self._costs(now)
        me = self.world(feet)
        E = [self.world(e) for e in enemies]
        far = lambda q: min((math.hypot(q[0] - e[0], q[1] - e[1]) for e in E), default=self.w) / self.w
        if self.flee_goal is not None and (now - self.flee_t > 2.5 or math.hypot(self.flee_goal[0] - me[0], self.flee_goal[1] - me[1]) < 0.05 * self.w
                                           or (now - self.flee_t > 1.0 and far(self.flee_goal) < far(me))):
            self.flee_goal = None
        if self.flee_goal is None:
            head = self.dir * math.pi / 4 if self.dir is not None else None
            al = self.world(ally) if ally else None
            best, bs = None, -1e9
            for r in (0.28, 0.18):
                for i in range(16):
                    a = i * math.pi / 8
                    q = (me[0] + math.cos(a) * r * self.w, me[1] + math.sin(a) * r * self.w * 0.8)
                    ci, cj = self.cell(*q)
                    if C[cj, ci] >= GAS or (self.gas_d is not None and self.gas_d[cj, ci] < 6):
                        continue
                    mid = ((me[0] + q[0]) / 2, (me[1] + q[1]) / 2)
                    s = 3.0 * min(far(q), 0.5) + 3.0 * min(far(mid), 0.3)
                    s -= 0.0 if self._clear(me, q, 5.0) else 0.35
                    if head is not None:
                        s += 0.15 * math.cos(a - head)
                    if al:
                        s -= 0.8 * math.hypot(q[0] - al[0], q[1] - al[1]) / self.w
                    if s > bs:
                        best, bs = q, s
            if best is None:
                return None
            self.flee_goal, self.flee_t = best, now
        return self.screen(self.flee_goal)

    def out_of_gas(self, feet, now, margin=0.11, away=None):
        """Кратчайшая дорога туда, где до газа не меньше margin. None - газа на карте нет."""
        self._costs(now)
        if self.gas_d is None:
            return None
        need = margin * SW / CELL
        D, C = self.gas_d, self.cost
        # выбрали выход - идём к нему, а не ищем новый каждые полсекунды: в тупике из-за этого метались туда-сюда до смерти
        g = self.gas_goal
        if g is not None:
            i, j = self.cell(*g[:2])
            me = self.world(feet)
            if now - g[2] < 3.0 and now - self.gas_goal_t < 0.6 and D[j, i] >= 0.6 * need and C[j, i] < WALL \
                    and math.hypot(g[0] - me[0], g[1] - me[1]) > 1.2 * CELL * self.k:
                self.gas_goal_t = now
                a = self.route(feet, self.screen(g[:2]), now, kind="газ-цель")
                if a is not None and self.path_ok:
                    return a
            self.gas_goal = None
        a = self.route(feet, None, now, done=lambda i, j: D[j, i] >= need and C[j, i] < WALL, kind="газ")
        if a is not None and self.path_ok and self.path:
            self.gas_goal, self.gas_goal_t = (*self.path[-1], now), now
        return a


class Movers:
    """Скорость врагов по карте (сдвиг камеры вычтен). Нужна только для прыжка Эль Примо."""
    def __init__(self):
        self.items = []

    def feed(self, pts, now, w):
        """pts - [мир x, мир y] врагов в этом кадре."""
        old, self.items = self.items, []
        for p in pts:
            m = min(old, key=lambda t: math.hypot(t[-1][1] - p[0], t[-1][2] - p[1]), default=None)
            if m is not None and math.hypot(m[-1][1] - p[0], m[-1][2] - p[1]) / w < 0.05:
                old.remove(m)
            else:
                m = []
            m.append((now, p[0], p[1]))
            self.items.append([q for q in m if now - q[0] < 0.45])
        self.items += [t for t in old if now - t[-1][0] < 0.35]          # мигнул - помним

    def velocity(self, p, w):
        """(vx, vy) врага в точке мира p, блоков в секунду; None - стоит или ещё непонятно."""
        t = min(self.items, key=lambda t: math.hypot(t[-1][1] - p[0], t[-1][2] - p[1]), default=None)
        if t is None or len(t) < 4 or math.hypot(t[-1][1] - p[0], t[-1][2] - p[1]) / w > 0.03 or t[-1][0] - t[0][0] < 0.2:
            return None
        a = np.array(t)
        tt = a[:, 0] - a[:, 0].mean()
        s = float((tt * tt).sum())
        vx, vy = float((tt * a[:, 1]).sum()) / s / w / TILE[0], float((tt * a[:, 2]).sum()) / s / w / TILE[1]
        v = math.hypot(vx, vy)
        return (vx, vy) if 0.8 < v < 9 else None


def tiles_between(a, b, w):
    """Расстояние в блоках: по вертикали блок на экране ниже, поэтому доли ширины врут."""
    return math.hypot((b[0] - a[0]) / TILE[0], (b[1] - a[1]) / TILE[1]) / w


def lead(p, v, tiles, w):
    """Точка на tiles блоков дальше p по ходу движения v (блоки/с)."""
    n = math.hypot(*v)
    return p[0] + v[0] / n * tiles * TILE[0] * w, p[1] + v[1] / n * tiles * TILE[1] * w
