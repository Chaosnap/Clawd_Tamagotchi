"""Reference model of palette_engine: HARDWARE.md section 13."""
THEME = {1: ((141, 16), (189, 28), (77, 12)), 2: ((256, 0), (169, 0), (46, 0)), 3: ((220, 0), (236, 0), (256, 0))}


class Palette:
    def __init__(self):
        self.lvl = [0] * 16                              # mul_rg, mul_b, add_rg, add_b of each level
        self.base = [[0, 0, 0] for _ in range(64)]
        self.fade, self.flash, self.theme, self.sat = 128, 0, 0, 128
        self.unlit = 0xF0FF8000 << 32
        self.cyc = [dict(sel=0, per=0, phase=0, timer=0) for _ in range(4)]

    def write(self, a, v):
        if a >= 0x1580:
            i, b = (a - 0x1580) >> 1, a & 1
            if b:
                self.base[i][2] = v & 255
            else:
                self.base[i][:2] = [v >> 8, v & 255]
        elif a < 0x1510:
            self.lvl[a & 15] = v
        elif a < 0x1514:
            setattr(self, ("fade", "flash", "theme", "sat")[a & 3], v & 3 if a == 0x1512 else min(v, 255))
        elif a < 0x1518:
            s = 16 * (a & 3)
            self.unlit = self.unlit & ~(0xFFFF << s) | v << s
        elif a & 1:
            self.cyc[a >> 1 & 3]["per"] = min(v, 255)
        else:
            self.cyc[a >> 1 & 3].update(sel=v, phase=0, timer=0)

    def step(self):
        for c in self.cyc:
            top = c["sel"] >> 8 & 7
            if c["timer"] + 1 >= c["per"]:
                c["timer"] = 0
                if c["sel"] & 0x4000:
                    c["phase"] = top if c["phase"] == 0 else c["phase"] - 1
                else:
                    c["phase"] = 0 if c["phase"] >= top else c["phase"] + 1
            else:
                c["timer"] += 1

    def colour(self, idx):
        c, lev = idx & 63, idx >> 6
        src = c
        for k in self.cyc:
            first, n = k["sel"] & 63, (k["sel"] >> 8 & 7) + 1
            if k["sel"] & 0x8000 and 0 <= c - first < n:
                src = (first + (c - first + k["phase"]) % n) & 63
                break
        ch = list(self.base[src])
        if not self.unlit >> c & 1:
            w = self.lvl[lev * 4:lev * 4 + 4]
            mul, add = (w[0] >> 8, w[0] & 255, w[1] & 255), (w[2] >> 8, w[2] & 255, w[3] & 255)
            ch = [min(255, (a * m >> 7) + d) for a, m, d in zip(ch, mul, add)]
        y = (ch[0] * 77 + ch[1] * 151 + ch[2] * 28) >> 8
        if self.theme:
            ch = [(y * k >> 8) + a for k, a in THEME[self.theme]]
        else:
            ch = [max(0, min(255, y + ((a - y) * self.sat >> 7))) for a in ch]
        return tuple(min(255, (a * self.fade >> 7) + self.flash) for a in ch)

    def table(self):
        return [self.colour(i) for i in range(256)]
