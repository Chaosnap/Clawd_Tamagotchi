"""Reference model of life_engine (HARDWARE.md section 9) for a random word that stays the same during a pass."""
from motion import clamp


def hash8x(x, y):
    m = 0xFFFF
    a = x ^ ((y << 7 | y >> 9) & m)
    b = a + (a << 3) & m
    c = b ^ b >> 5
    d = c + (c << 4) & m
    return d ^ d >> 7


def about0(r, n):
    n = min(n, 7)
    return 0 if n == 0 else (r & 127 & ~(127 << n)) - (1 << (n - 1)) + (r >> 7 & 1)


def near(d, s):
    return d if s == 0 else (d >> s) + (d >> (s - 1) & 1)


class Life:
    def __init__(self, n=384):
        self.n = n
        self.c = [None] * n                                      # dict(e, g, map, sp, x, y, vx, vy)
        self.spec = [[0] * 8 for _ in range(8)]
        self.attr = [[0] * 4 for _ in range(4)]
        self.mean = [[0, 0, 0, 0] for _ in range(8)]
        self.veg = [0] * 1024
        self.pop = [0] * 8
        self.night = self.eco = 0
        self.queue, self.clear, self.kill = [], set(range(8)), None
        self.births = self.deaths = 0
        self.query = (0, 0, 0, 0)                                # x, y, species mask, map
        self.near = (0xFFFF, 0xFFFF, 0)
        self.hue = [0] * 8
        self.free = None                                         # last free slot seen, kept from one update to the next

    def awake(self, c):
        f = self.spec[c["sp"]][0]
        night = self.night ^ (c["g"] >> 9 & 1)
        return bool(f & 1 and (f & (64 if night else 32) or not f & 96))

    def settle(self, c, nx, ny):
        s = self.spec[c["sp"]]
        x0, x1, y0, y1 = (s[2] & 2047) * 16, (s[3] & 2047) * 16, (s[4] & 1023) * 16, (s[5] & 1023) * 16
        if nx < x0 or nx > x1:
            nx, c["vx"] = x0 if nx < x0 else x1, -c["vx"]
        if s[0] & 4:
            ny = y1
        elif ny < y0 or ny > y1:
            ny, c["vy"] = y0 if ny < y0 else y1, -c["vy"]
        c["x"], c["y"] = nx & 0x7FFF, ny & 0x3FFF
        a = self.mean[c["sp"]]
        for k, v in enumerate((c["x"], c["y"], c["vx"], c["vy"])):
            a[k] += v - (a[k] >> 5)

    def tick(self, rng, tick):
        def bits(hi, lo):
            return rng >> lo & ((1 << (hi - lo + 1)) - 1)
        cmd = None
        cnt, best = [0] * 8, (0xFFFF, 0xFFFF, 0)
        todo, self.queue = self.queue, []
        flip = sum((rng >> 4 * i & 15 == 15) << i for i in range(6))
        flip |= flip << 6
        for i in range(self.n):
            c = self.c[i]
            serve = cmd                                          # a command is taken up one slot before it is served
            if cmd is None and todo:
                cmd = [todo[0][0], todo.pop(0)]
            fresh = False
            if c and (c["sp"] in self.clear or self.kill == i):
                c = self.c[i] = None
                serve = cmd
            if c is None:
                self.free = i
                if serve is None or serve[0] == 0:
                    continue
                n, mp, sp, x, y, g = serve[1]
                serve[0] -= 1
                if serve[0] == 0:
                    cmd = None
                c = self.c[i] = dict(e=100, g=bits(11, 0) if g == 0xFFFF else g & 0xFFF, map=mp, sp=sp, vx=0, vy=0)
                fresh, self.free = True, None
                self.settle(c, (x & 2047) * 16 + bits(16, 12) * 16 - 256, (y & 1023) * 16 + bits(21, 17) * 16 - 256)
            s, sp = self.spec[c["sp"]], c["sp"]
            f, st = s[0], s[1]
            if not fresh:
                if not self.awake(c):
                    cnt[sp] += 1
                    continue
                g, top, wx, wy = c["g"], f >> 8, c["vx"], c["vy"]
                top = min(127, top + (top >> 3) * (g >> 3 & 1) + (top >> 2) * (g >> 4 & 1))
                if bits(31, 30) == 0:
                    wx, wy = wx + about0(bits(7, 0), st & 15), wy + about0(bits(15, 8), st & 15)
                if f & 2:
                    a = [v >> 5 for v in self.mean[sp]]
                    coh, ali = (st >> 4 & 15) + 4, st >> 8 & 15
                    wx, wy = (wx + clamp(near(a[0] - c["x"], coh), -3, 3) + near(a[2] - wx, ali), wy + clamp(near(a[1] - c["y"], coh), -3, 3) + near(a[3] - wy, ali))
                    if abs(wx) < top // 2:
                        wx += -1 if wx < 0 else 1
                if f & 8:
                    for q in self.attr:
                        if q[3] & 0x8000 and q[3] & 15 == c["map"] and q[2] >> 8 + sp & 1:
                            dx, dy = (q[0] & 2047) - (c["x"] >> 4), (q[1] & 1023) - (c["y"] >> 4)
                            if abs(dx) + abs(dy) < (q[2] & 255) + 8 * (g >> 5 & 3):
                                k = (st >> 12) * (-1 if q[3] & 0x4000 else 1)
                                wx, wy = wx + k * ((dx > 0) - (dx < 0)), wy + k * ((dy > 0) - (dy < 0))
                ty = top // 2 if f & 2 else top
                c["vx"], c["vy"] = clamp(wx, -top, top), 0 if f & 4 else clamp(wy, -ty, ty)
                self.settle(c, c["x"] + c["vx"], c["y"] + c["vy"])
                if f & 16 and self.eco and (tick + i) % 32 == 0:
                    a = (c["map"] & 7) * 128 + (c["x"] >> 7 & 127)
                    v = self.veg[a] & 255 if c["map"] < 8 else 0
                    if v >= 8 and c["e"] < 200:
                        self.veg[a] -= 4
                        c["e"] += 6
                    c["e"] -= bits(7, 0) <= (255, 204, 170, 145)[g >> 7 & 3]
                    if c["e"] == 0:
                        self.deaths += 1
                        self.c[i] = None
                        continue
                    if c["e"] > 160 and self.free is not None and self.pop[sp] < s[6] >> 8:
                        c["e"] >>= 1
                        self.c[self.free] = dict(c, g=g ^ flip)
                        cnt[sp] += self.free < i
                        self.free = None
                        self.births += 1
                        self.pop[sp] += 1
            qx, qy, mask, mp = self.query
            if mask >> sp & 1 and mp == c["map"]:
                d = abs((c["x"] >> 4) - (qx & 2047)) + abs((c["y"] >> 4) - (qy & 1023))
                if d < best[1]:
                    best = (i, d, c["g"])
            cnt[sp] += 1
        self.queue = todo
        self.pop, self.near, self.clear, self.kill = cnt, best, set(), None

    def word(self, i):
        c = self.c[i]
        return 0 if c is None else c["e"] << 64 | c["g"] << 52 | c["map"] << 48 | c["sp"] << 45 | (c["vy"] & 255) << 37 | (c["vx"] & 255) << 29 | c["y"] << 15 | c["x"]

    def draw(self, view_map, tick, forms):
        out = []
        for i, c in enumerate(self.c):
            if c is None or c["map"] != view_map or not self.awake(c):
                continue
            s = self.spec[c["sp"]]
            if s[0] & 128 and hash8x(i, tick >> 4) & 3:
                continue
            moving = c["vx"] != 0 or c["vy"] != 0
            w = forms[(s[7] >> 12) * 2 + (tick >> 2 & 1 if moving else 0)]
            a, b, h = s[7] & 63, s[7] >> 6 & 63, self.hue[c["g"] & 7]
            if c["g"] & 0x400:
                a, b = b, a
            if c["g"] & 0x800:
                a = h
            for p in range(32):
                v = w >> 62 - 2 * p & 3
                if v:
                    x = 7 - p % 8 if c["vx"] < 0 else p % 8
                    out.append(((c["x"] >> 4) + x - 4, (c["y"] >> 4) + p // 8 - 4, (h, a, b)[v - 1]))
        return out
