"""Reference model of the compositor (HARDWARE.md section 12): paints one frame, 96 rows of 160 (level, colour) pairs.

Also used by the asset tools to look at scenes without the RTL."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from life import hash8x

W, H = 160, 96
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
FLIPX, FLIPY, GHOST, WHITE, RECT, SCREEN, X2, HIDE = 0x80, 0x100, 0x400, 0x800, 0x1000, 0x2000, 0x4000, 0x8000
UNLIT = 0xF0FF_8000_0000_0000


def signed(v, bits):
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >> (bits - 1) else v


def hash16(x, y):
    return hash8x(x & 0xFFFF, y & 0xFFFF)


def pose_rows(h, w, pose):
    """(row relative to the feet line, source row, shift right, tilt step) from the bottom up"""
    t, s, k, q = signed(pose, 4), signed(pose >> 4, 4), signed(pose >> 8, 3), pose >> 11 & 31
    total = h + k
    for line in range(total - 1, -1, -1):
        if k >= 0:
            src = line if line <= q else max(q, line - k)
        else:
            src = line if line < q + 1 + k else line - k
        if src >= h:
            continue
        for i in range(abs(t) + 1 if t and src == q + 1 else 1):
            yield line - i - total, src, s * (total - 1 - line + i) >> 4, t if src <= q else 0, total


class Frame:
    """Everything the compositor looks at. gfx: list of 32-bit rows; cells(x, y): map word; ents: 64 lists of 16 words."""

    def __init__(self, gfx, subpal, hills, tiles, mapdim):
        self.gfx, self.subpal, self.hills, self.tiles, (self.w, self.h, self.wrap) = gfx, subpal, hills, tiles, mapdim
        self.cam, self.map, self.mode, self.bg, self.stars, self.layers, self.ambient = (0, 0), 0, 0, (0, 0, 0), 0, 0x1FF, 48
        self.lights, self.unlit, self.tick, self.ents, self.plots = [(0, 0, 0)] * 8, UNLIT, 0, [], {"ca": [], "life": [], "part": []}

    def around(self, x):
        return (x + 176) % (self.w * 8) - 176 if self.wrap else x

    def put(self, x, y, c, lv=3):
        if 0 <= x < W and 0 <= y < H:
            self.px[y][x] = (lv, c)

    def backdrop(self, land=False):
        (a, b, c), (cx0, cy0) = self.bg if self.layers & 1 else (0, 0, 0), self.cam
        mode = self.mode if self.layers & 1 else 0
        for x in range(W):
            wx, half = x + cx0, x + (cx0 >> 1)
            near, far = self.hills[half >> 1 & 255] >> 8, self.hills[(x + (cx0 >> 2)) >> 1 & 255] & 255
            for y in range(H):
                wy = y + cy0
                tx, ty = (half, y + (cy0 >> 1)) if c & 0x8000 else (wx, wy)
                col = a & 63
                if mode == 1:
                    d = (a & 255) - wy
                    if d <= 0:
                        col = 54
                    elif d <= near:
                        col = c & 63 if d == near and c & 0x8000 else 54
                    elif d <= far:
                        col = c >> 6 & 63 if d == far and c & 0x8000 else 53
                    elif land:
                        continue
                    else:
                        band = min(4, ((min(d, 511) * (b & 255) >> 4) + BAYER[wy & 3][wx & 3]) >> 4)
                        g = hash16((x + (cx0 >> 3)) & 255, wy)
                        col = 55 if g >> 8 == 0 and g & 255 < self.stars and band else 52 - band
                elif mode == 2:
                    cell = a if wy < (c & 255) else b
                    v = self.gfx[((cell & 1023) + (wy >> 3 & 1) * 2 + (wx >> 3 & 1) & 1023) * 8 + (wy & 7)] >> 28 - 4 * (wx & 7) & 15
                    col = self.subpal[(cell >> 10 & 15) * 16 + v] if v else 0
                elif mode == 3:
                    col = c & 63 if hash16(tx >> 3, ty >> 2) & 255 < b >> 8 else a >> 6 & 63 if hash16(tx, ty) & 255 < (b & 255) else a & 63
                elif mode == 4:
                    g, lx, ly = hash16(tx >> 4, ty >> 4), tx & 15, ty & 15
                    if (ly == 8, lx == 8, (ly == 8 and lx <= 8) or (lx == 8 and ly >= 8), ly == 8 or (6 <= lx <= 10 and 6 <= ly <= 10))[g & 3]:
                        col = (b & 63) + ((lx + ly) >> 2 & 3) & 63 if g & 4 else a >> 6 & 63
                self.put(x, y, col)

    def tile_pass(self, front):
        cx, cy = self.cam
        for ty in range(cy >> 3, (cy >> 3) + 13):
            for tx in range(cx >> 3, (cx >> 3) + 21):
                if not 0 <= ty < self.h or not (self.wrap or 0 <= tx < self.w):
                    continue
                cell = self.tiles[ty * self.w + (tx % self.w if self.wrap else tx)]
                if cell & 1023 and (cell >> 14 == 3) == front:
                    for r in range(8):
                        row = self.gfx[(cell & 1023) * 8 + r]
                        for c in range(8):
                            v = row >> 28 - 4 * c & 15
                            if v:
                                self.put(tx * 8 - cx + c, ty * 8 - cy + r, self.subpal[(cell >> 10 & 15) * 16 + v])

    def entity(self, e):
        flags, attr = e[4], e[5]
        fixed = bool(flags & SCREEN)
        cx, cy = (0, 0) if fixed else self.cam
        px, feet = signed(e[0], 16) >> 5, (signed(e[1], 16) >> 5) - cy
        rect = bool(flags & RECT)
        ww, h, scale = e[7] >> 8 & 7, e[7] & 255, 2 if flags & X2 and not rect else 1
        w = e[7] >> 8 if rect else ww * 8
        place = (lambda v: v) if fixed else self.around
        odd = cx & 1
        if attr & 0x800 and e[11] & 1:
            n = 3 * w * scale // 8
            left = place(px - n - cx)
            for i in range(2 * n):
                if (left + i ^ feet ^ odd) & 1 == 0:
                    self.put(left + i, feet, 0)
        left = place(px - w * scale // 2 - cx)
        frame = e[8] >> 8 & 15 if e[8] >> 5 & 3 == 3 else 0 if e[8] & 0x80 else e[9] & 15
        for rel, src, sway, tilt, total in pose_rows(h, w, 0 if rect else e[15]):
            for c in range(w):
                if rect:
                    col = 47 if flags & WHITE else e[6] & 63
                else:
                    v = self.gfx[(e[6] + frame * ww * h + src * ww + (c >> 3)) & 0x3FFF] >> 28 - 4 * (c & 7) & 15
                    if not v:
                        continue
                    col = 47 if flags & WHITE else self.subpal[(attr >> 4 & 31) * 16 + v]
                x, y = c + sway, rel + (tilt * (c - w // 2) >> 4)
                if flags & FLIPX and not rect:
                    x = w - 1 - x
                if flags & FLIPY and not rect:
                    y = -1 - y - total
                for i in range(scale * scale):
                    sx, sy = left + x * scale + i % scale, feet + y * scale + i // scale
                    if not (flags & GHOST and (sx ^ sy ^ odd) & 1):
                        self.put(sx, sy, col)

    def entities(self, layer):
        n = 0
        for e in self.ents:
            if e[4] & 1 and not e[4] & HIDE and e[5] >> 9 & 3 == layer and (e[4] & SCREEN or e[5] & 15 == self.map):
                self.entity(e)
                n += 1
        return n

    def stream(self, name):
        for x, y, c in self.plots[name]:
            self.put(self.around(x - self.cam[0]), y - self.cam[1], c)

    def lighting(self):
        cx, cy = self.cam
        on = []
        for i, (x, y, ctl) in enumerate(self.lights):
            if ctl & 0x8000:
                r = max(0, (ctl & 255) - (hash8x(self.tick >> 3, i) & ((1 << (ctl >> 12 & 7)) - 1)))
                on.append((self.around(signed(x, 12) - cx), signed(y, 12) - cy, r * r, ctl >> 8 & 15))
        for y in range(0, H, 2):
            for x in range(W):
                total = min(63, self.ambient + sum(min(63, max(0, r2 - (x - lx) ** 2 - (y - ly) ** 2) >> sh) for lx, ly, r2, sh in on))
                for j in (0, 1):
                    c = self.px[y + j][x][1]
                    self.px[y + j][x] = (3 if self.unlit >> c & 1 else min(3, (total + BAYER[(y + j + cy) & 3][(x + cx) & 3]) >> 4), c)

    def render(self):
        self.px = [[(3, 0)] * W for _ in range(H)]
        on = [self.layers >> i & 1 for i in range(9)]
        self.backdrop()
        if on[3] and self.entities(0) and on[0] and self.mode == 1:
            self.backdrop(land=True)
        if on[1]:
            self.tile_pass(False)
        if on[2]:
            self.stream("ca")
        if on[3]:
            self.entities(1)
        if on[4]:
            self.tile_pass(True)
        if on[3]:
            self.entities(2)
        if on[5]:
            self.stream("life")
        if on[6]:
            self.stream("part")
        if on[7]:
            self.lighting()
        if on[8]:
            self.entities(3)
        return self.px
