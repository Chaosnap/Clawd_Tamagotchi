"""Reference model of particle_engine (HARDWARE.md section 8) for a random word that stays the same during a pass."""
from motion import SOLID, PLAT, clamp, s16


def s8(v):
    v &= 255
    return v - 256 if v & 128 else v


def below(r, n):
    return r & 127 & ~(127 << n)


def about0(r, n):
    return 0 if n == 0 else below(r, n) - (1 << (n - 1)) + (r >> 7 & 1)


def frac(v, r, n):
    return (v + below(r, n)) >> n


def lim(v):
    return clamp(v, -127, 127)


class Pool:
    def __init__(self, n=512):
        self.n = n
        self.p = [[0, 0, 0, 0, 0, 0] for _ in range(n)]           # x, y, vx, vy, life, kind
        self.em = [[0] * 8 for _ in range(16)]
        self.ty = [[0] * 4 for _ in range(16)]
        self.acc = [0] * 16
        self.wind = self.live = self.drop = 0

    def tick(self, rng, cam, m):
        def bits(hi, lo):
            return rng >> lo & ((1 << (hi - lo + 1)) - 1)
        debt = []
        for i, e in enumerate(self.em):
            s = self.acc[i] + e[5]
            debt.append((s >> 8 if e[7] & 1 else 0) + (e[7] >> 8))
            if e[7] & 1:
                self.acc[i] = s & 255
            e[7] &= 255
        em, self.live = 0, 0
        for q in self.p:
            x, y, vx, vy, life, kind = q
            if life == 0:
                if not any(debt):
                    continue
                while not debt[em]:
                    em = (em + 1) % 16
                e = self.em[em]
                debt[em] -= 1
                em = (em + 1) % 16
                ox = (e[0] << 4) + (bits(7, 0) * (e[2] & 255) >> 4) + (cam[0] * 16 if e[7] & 2 else 0)
                oy = (e[1] << 4) + (bits(15, 8) * (e[2] >> 8) >> 4) + (cam[1] * 16 if e[7] & 2 else 0)
                cap = lambda v: min(v & 15, 7)
                vx = lim(s8(e[3]) + about0(bits(7, 0), cap(e[4])))
                vy = lim(s8(e[3] >> 8) + about0(bits(15, 8), cap(e[4] >> 4)))
                life = min(255, max(1, (e[6] & 255) + below(bits(22, 16), cap(e[4] >> 8))))
                q[:] = [s16(ox), s16(oy), vx, vy, life, e[6] >> 8 & 15]
                self.live += 1
                continue
            life -= 1
            q[4] = life
            if life == 0:
                continue
            dyn, hit = self.ty[kind][0], self.ty[kind][1]
            wy = vy + frac(s8(dyn), bits(6, 0), 4)
            wx = vx + (frac(self.wind - vx, bits(13, 7), dyn >> 8 & 7) if dyn & 0x800 else 0)
            t = min(dyn >> 12, 7)
            wx += about0(bits(21, 14), t)
            wy += about0(bits(29, 22), max(0, t - 1))
            d = hit >> 9 & 7
            if d:
                wx, wy = wx - frac(wx, bits(9, 3), d), wy - frac(wy, bits(26, 20), d)
            vx, vy, ox, oy = lim(wx), lim(wy), x, y
            x, y = s16(x + vx), s16(y + vy)
            sx, sy = (x >> 4) - cam[0], (y >> 4) - cam[1]
            if m.wrap:
                sx = (sx + 176) % (m.w * 8) - 176
            if not (-64 <= sx <= 223 and -64 <= sy <= 127):
                life = 0
            elif hit & 3:
                a = m.at(x >> 4, y >> 4)
                if a == SOLID or (a == PLAT and vy > 0):
                    x, y = ox, oy
                    if hit & 3 == 1:
                        kind = hit >> 2 & 15
                        life, vx, vy = 6 if kind else 0, bits(3, 0) - 8, -8
                    elif hit & 3 == 2:
                        vx, vy = (0, 0) if -4 < vy < 4 else (vx - (vx >> 2), -(vy >> 1))
                    else:
                        vx = vy = 0
            q[:] = [x, y, vx, vy, life, kind]
            self.live += life != 0
        self.drop = sum(debt)

    def draw(self):
        """plots in order"""
        out = []
        for i, (x, y, vx, vy, life, kind) in enumerate(self.p):
            if not life:
                continue
            _, hit, c0, c1 = self.ty[kind]
            shape = hit >> 6 & 7
            if (hit & 0x1000 and (life ^ i) >> 1 & 3 == 0) or (shape == 7 and not life & 2):
                continue
            s = min(3, life >> (c0 >> 12))
            col = (c0, c0 >> 6, c1, c1 >> 6)[s] & 63
            g = (vx < 0) - (vx > 0)
            px = [[(0, 0)], [(0, 0), (0, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 0), (0, 1), (1, 1)], [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)],
                  [(0, -k) for k in range(4)], [(g * k, -k) for k in range(3)], [(0, 0)]][shape]
            out += [((x >> 4) + a, (y >> 4) + b, col) for a, b in px]
        return [((a + 2048) % 4096 - 2048, (b + 2048) % 4096 - 2048, c) for a, b, c in out]
