"""Reference model of ca_engine (HARDWARE.md section 10) for a random word that stays the same during a tick."""
from life import hash8x

E, WALL, SAND, WATER, OIL, LAVA, FIRE, SMOKE, STEAM, PLANT, WOOD, ICE, ACID, POWDER, SEED, SPRING = range(16)
D = {SMOKE: 0, STEAM: 0, FIRE: 0, E: 1, OIL: 2, WATER: 3, ACID: 4, LAVA: 5, SEED: 6, POWDER: 7, SAND: 8}
LIQ, GAS = {OIL, WATER, ACID, LAVA}, {SMOKE, STEAM, FIRE}
RULES = {}
W, H = 160, 96


def _r(a, b, x, y, n):
    RULES[(a, b)] = (x, y, n)
    RULES[(b, a)] = (y, x, n)


_r(FIRE, PLANT, FIRE, FIRE, 1); _r(FIRE, WOOD, FIRE, FIRE, 2); _r(FIRE, OIL, FIRE, FIRE, 0); _r(FIRE, POWDER, FIRE, FIRE, 0); _r(FIRE, WATER, E, STEAM, 0)
_r(FIRE, ICE, WATER, E, 1); _r(FIRE, E, SMOKE, E, 4); _r(LAVA, WATER, WALL, STEAM, 0); _r(LAVA, ICE, WALL, WATER, 0); _r(LAVA, SAND, LAVA, WALL, 6)
for f in (PLANT, WOOD, OIL, POWDER):
    _r(LAVA, f, LAVA, FIRE, 1)
_r(WATER, PLANT, PLANT, PLANT, 4); _r(WATER, SEED, PLANT, WATER, 3); _r(WATER, ICE, ICE, ICE, 7)
for m in range(16):
    if m not in (E, ACID, WATER):
        _r(ACID, m, E, E, 2)
_r(ACID, WATER, WATER, WATER, 4); _r(SPRING, E, SPRING, WATER, 2); _r(SMOKE, E, E, E, 5); _r(STEAM, E, E, E, 6); _r(STEAM, WALL, WATER, WALL, 6)


def sinks(u, l, calm):
    return u in D and l in D and D[u] > D[l] and (calm or FIRE not in (u, l))


def block(c, out, rng, rule, odd):
    """new contents of a 2 x 2 block"""
    def bit(n):
        return rng >> n & 1
    c = list(c)
    if rule:
        n = sum(m != E for m in c)
        if WALL in c:
            return c
        if n == 2:
            k = 2 if (c[0] == E) == (c[1] == E) else 1
            return [c[i ^ k] for i in range(4)]
        return c[::-1] if n == (1 if odd else 3) else c
    i, j = ((0, 1), (2, 3), (0, 2), (1, 3))[rng & 3]
    q = RULES.get((c[i], c[j]))
    if q and (rng >> 2) & ((1 << q[2]) - 1) == 0 and not (ACID in (c[i], c[j]) and (out[i] or out[j])):
        c[i], c[j] = q[0], q[1]
    calm = FIRE not in c or rng >> 9 & 7 == 0
    moved = False
    for u in (0, 1):
        if sinks(c[u], c[u + 2], calm) and not ({c[u], c[u + 2]} & {LAVA, OIL} and bit(12 + u)):
            c[u], c[u + 2] = c[u + 2], c[u]
            moved = True
    if moved:
        return c
    s0, s1 = sinks(c[0], c[3], calm) and c[1] in D and bit(15), sinks(c[1], c[2], calm) and c[0] in D and bit(16)
    if s0 and (not s1 or not bit(14)):
        c[0], c[3] = c[3], c[0]
    elif s1:
        c[1], c[2] = c[2], c[1]
    else:
        for a, b, kind, pick in ((2, 3, LIQ, max), (0, 1, GAS, min)):
            x, y = c[a], c[b]
            if x in D and y in D and D[x] != D[y] and pick((x, y), key=D.get) in kind and (calm or FIRE not in (x, y)):
                c[a], c[b] = y, x
                break
    return c


class Sand:
    def __init__(self):
        self.g = [[E] * W for _ in range(H)]
        self.phase = self.count = self.val = 0

    def generation(self, rng, rule, sel):
        oy = self.phase & 1
        ox = oy if rule else (self.phase ^ self.phase >> 1) & 1
        g = self.g
        for y in range(-oy, H, 2):
            for x in range(-ox, W, 2):
                p = [(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)]
                out = [not (0 <= a < W and 0 <= b < H) for a, b in p]
                c = [WALL if o else g[b][a] for o, (a, b) in zip(out, p)]
                for o, (a, b), m in zip(out, p, block(c, out, rng, rule, oy)):
                    if not o:
                        g[b][a] = m
        self.phase = self.phase + 1 & 3
        self.count = sum(r.count(sel) for r in g)

    def command(self, op, x, y, w, h, prob, only, mat, rng):
        r = w & 31
        if op == 2:
            if x < W and y < H:
                self.val = self.g[y][x]
            return
        if op == 3:
            self.g = [[E] * W for _ in range(H)]
            return
        x0, y0, x1, y1 = (x, y, x + w, y + h) if op == 1 else (x - r, y - r, x + r + 1, y + r + 1) if op == 4 else (0, 0, 0, 0)
        if x0 >= W or y0 >= H:
            return
        for b in range(max(0, y0), min(H, y1)):
            for a in range(max(0, x0), min(W, x1)):
                if (op == 1 or (a - x) ** 2 + (b - y) ** 2 <= r * r) and (not only or self.g[b][a] == E) and (prob == 255 or rng >> 8 * (2 * (b & 1) + (a & 1)) & 255 < prob):
                    self.g[b][a] = mat

    def draw(self, ox, oy, matcol, tick, sel):
        out = []
        for r in range(H // 2):
            for c in range(W // 2):
                for k in range(4):
                    x, y = 2 * c + (k & 1), 2 * r + (k >> 1)
                    m = self.g[y][x]
                    if m:
                        alt = (hash8x(x, y) ^ (tick >> 2 if m in (FIRE, LAVA) else 0)) & 1
                        out.append(((ox + x + 2048) % 4096 - 2048, (oy + y + 2048) % 4096 - 2048, matcol[m] >> 6 * alt & 63))
        self.count = sum(q.count(sel) for q in self.g)
        return out
