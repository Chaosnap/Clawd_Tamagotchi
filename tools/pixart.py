"""Pixel drawing library of CLAWD.OS (Python standard library only).

Colours are palette numbers from assets/palette.py; None is transparent.
See docs/spec/ASSETS.md for the rules that drawings have to follow.
"""
import os
import random
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "assets"))
import palette as P  # noqa: E402

LOOP, ONCE, PINGPONG, HOLD = 0, 1, 2, 3
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]

# 3x5 capitals, digits and a few signs, for tiny lettering inside pictures and for preview labels
_GLYPHS = """
A .#. #.# ### #.# #.#|B ##. #.# ##. #.# ##.|C .## #.. #.. #.. .##|D ##. #.# #.# #.# ##.|E ### #.. ##. #.. ###
F ### #.. ##. #.. #..|G .## #.. #.# #.# .##|H #.# #.# ### #.# #.#|I ### .#. .#. .#. ###|J ..# ..# ..# #.# .#.
K #.# #.# ##. #.# #.#|L #.. #.. #.. #.. ###|M #.# ### ### #.# #.#|N ##. #.# #.# #.# #.#|O .#. #.# #.# #.# .#.
P ##. #.# ##. #.. #..|Q .#. #.# #.# .#. ..#|R ##. #.# ##. #.# #.#|S .## #.. .#. ..# ##.|T ### .#. .#. .#. .#.
U #.# #.# #.# #.# ###|V #.# #.# #.# #.# .#.|W #.# #.# ### ### #.#|X #.# #.# .#. #.# #.#|Y #.# #.# .#. .#. .#.
Z ### ..# .#. #.. ###|0 ### #.# #.# #.# ###|1 .#. ##. .#. .#. ###|2 ##. ..# .#. #.. ###|3 ##. ..# .#. ..# ##.
4 #.# #.# ### ..# ..#|5 ### #.. ##. ..# ##.|6 .## #.. ### #.# ###|7 ### ..# .#. .#. .#.|8 ### #.# ### #.# ###
9 ### #.# ### ..# ##.|. ... ... ... ... .#.|: ... .#. ... .#. ...|! .#. .#. .#. ... .#.|? ##. ..# .#. ... .#.
- ... ... ### ... ...|+ ... .#. ### .#. ...|/ ..# ..# .#. #.. #..|_ ... ... ... ... ###|< ..# .#. #.. .#. ..#
> #.. .#. ..# .#. #..|= ... ### ... ### ...|# #.# ### #.# ### #.#|* ... #.# .#. #.# ...|% #.# ..# .#. #.. #.#
"""
FONT = {}
for _line in _GLYPHS.strip().splitlines():
    for _g in _line.split("|"):
        FONT[_g[0]] = _g[2:].split(" ")


class Canvas:
    """A picture of palette numbers. Drawing outside is clipped silently."""

    def __init__(self, w, h, fill=None):
        self.w, self.h, self.rig = w, h, None
        self.px = [[fill] * w for _ in range(h)]

    # --- single pixels and copies -------------------------------------------
    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = c
        return self

    def get(self, x, y):
        return self.px[y][x] if 0 <= x < self.w and 0 <= y < self.h else None

    def copy(self):
        c = Canvas(self.w, self.h)
        c.px = [r[:] for r in self.px]
        return c

    def crop(self, x, y, w, h):
        c = Canvas(w, h)
        for j in range(h):
            for i in range(w):
                c.px[j][i] = self.get(x + i, y + j)
        return c

    # --- shapes ---------------------------------------------------------------
    def rect(self, x, y, w, h, c):
        for j in range(max(0, y), min(self.h, y + h)):
            for i in range(max(0, x), min(self.w, x + w)):
                self.px[j][i] = c
        return self

    def frame(self, x, y, w, h, c):
        self.hline(x, y, w, c).hline(x, y + h - 1, w, c)
        return self.vline(x, y, h, c).vline(x + w - 1, y, h, c)

    def hline(self, x, y, w, c):
        return self.rect(x, y, w, 1, c)

    def vline(self, x, y, h, c):
        return self.rect(x, y, 1, h, c)

    def line(self, x0, y0, x1, y1, c):
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        e = dx + dy
        while True:
            self.set(x0, y0, c)
            if (x0, y0) == (x1, y1):
                return self
            e2 = 2 * e
            if e2 >= dy:
                e += dy
                x0 += sx
            if e2 <= dx:
                e += dx
                y0 += sy

    def disc(self, cx, cy, r, c):
        """Filled circle; cx, cy, r may be .5 values for even diameters."""
        for y in range(int(cy - r) - 1, int(cy + r) + 2):
            for x in range(int(cx - r) - 1, int(cx + r) + 2):
                if (x - cx) ** 2 + (y - cy) ** 2 <= (r + 0.2) ** 2:
                    self.set(x, y, c)
        return self

    def ring(self, cx, cy, r, c):
        for y in range(int(cy - r) - 1, int(cy + r) + 2):
            for x in range(int(cx - r) - 1, int(cx + r) + 2):
                if (r - 0.8) ** 2 < (x - cx) ** 2 + (y - cy) ** 2 <= (r + 0.2) ** 2:
                    self.set(x, y, c)
        return self

    def ellipse(self, x, y, w, h, c):
        """Filled ellipse inside the box x, y, w, h."""
        cx, cy, rx, ry = x + (w - 1) / 2, y + (h - 1) / 2, w / 2, h / 2
        for j in range(y, y + h):
            for i in range(x, x + w):
                if ((i - cx) / rx) ** 2 + ((j - cy) / ry) ** 2 <= 1.0:
                    self.set(i, j, c)
        return self

    def poly(self, pts, c):
        """Filled polygon (even-odd rule), outline included."""
        ys = [p[1] for p in pts]
        n = len(pts)
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for k in range(n):
                (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for a, b in zip(xs[::2], xs[1::2]):
                self.hline(int(a + 0.5), y, int(b + 0.5) - int(a + 0.5) + 1, c)
        for k in range(n):
            (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % n]
            self.line(int(x0), int(y0), int(x1), int(y1), c)
        return self

    # --- texture ----------------------------------------------------------------
    def dither(self, x, y, w, h, a, b, amount):
        """Ordered dither: `amount` 0..16 sixteenths of the pixels get b, the others a (None keeps the pixel)."""
        for j in range(y, y + h):
            for i in range(x, x + w):
                c = b if BAYER[j & 3][i & 3] < amount else a
                if c is not None:
                    self.set(i, j, c)
        return self

    def vgrad(self, x, y, w, h, colours):
        """Plain horizontal bands, no dithering."""
        for j in range(h):
            self.hline(x, y + j, w, colours[min(len(colours) - 1, j * len(colours) // h)])
        return self

    def speckle(self, x, y, w, h, c, density, seed=1):
        """Scattered single pixels on already painted pixels; density 0..1."""
        rnd = random.Random(seed)
        for j in range(y, y + h):
            for i in range(x, x + w):
                if rnd.random() < density and self.get(i, j) is not None:
                    self.set(i, j, c)
        return self

    def text(self, x, y, s, c):
        """Tiny 3x5 capitals, 4 pixels per character."""
        for ch in s.upper():
            for j, row in enumerate(FONT.get(ch, ["..."] * 5)):
                for i, v in enumerate(row):
                    if v == "#":
                        self.set(x + i, y + j, c)
            x += 4
        return self

    # --- whole pictures ------------------------------------------------------------
    def paste(self, other, x, y, flip=False):
        for j in range(other.h):
            row = other.px[j]
            for i in range(other.w):
                c = row[other.w - 1 - i] if flip else row[i]
                if c is not None:
                    self.set(x + i, y + j, c)
        return self

    def flipped(self):
        c = Canvas(self.w, self.h)
        c.px = [r[::-1] for r in self.px]
        return c

    def shifted(self, dx, dy):
        return Canvas(self.w, self.h).paste(self, dx, dy)

    def recolor(self, m):
        c = Canvas(self.w, self.h)
        c.px = [[m.get(v, v) for v in r] for r in self.px]
        return c

    def outline(self, c):
        """Draws c on every transparent pixel that touches (4 directions) a painted one."""
        o = self.copy()
        for y in range(self.h):
            for x in range(self.w):
                if self.px[y][x] is None and any(self.get(x + dx, y + dy) is not None for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    o.px[y][x] = c
        return o

    def colours(self):
        return {c for r in self.px for c in r if c is not None}

    @classmethod
    def ascii(cls, rows, key):
        """Canvas.ascii(["##.", ...], {'#': P.CRAB, '.': None}); a missing key is an error."""
        w = max(len(r) for r in rows)
        c = cls(w, len(rows))
        for y, r in enumerate(rows):
            for x, ch in enumerate(r.ljust(w, ".")):
                if ch in key:
                    c.px[y][x] = key[ch]
                elif ch not in ". ":
                    raise KeyError(f"character {ch!r} in row {y} has no colour")
        return c

    def save_png(self, path, scale=4, bg=None):
        rgb = [[P.RGB[c] if c is not None else bg for c in r] for r in self.px]
        write_png(path, rgb, scale)
        return self


def pose_word(tilt=0, sway=0, stretch=0, split=31):
    """The entity word `pose`, see HARDWARE.md section 12."""
    assert -8 <= tilt <= 7 and -8 <= sway <= 7 and -4 <= stretch <= 3 and 0 <= split <= 31
    return (tilt & 15) | (sway & 15) << 4 | (stretch & 7) << 8 | split << 11


def posed(sprite, pose, flipx=False, flipy=False):
    """What the hardware draws: a list of (x, y, colour) in drawing order. x counts from the left edge of the
    sprite, y from the feet line (the lowest row is y = -1). Reference model of the compositor."""
    def signed(v, bits):
        return v - (1 << bits) if v >> (bits - 1) else v
    t, s, k = signed(pose & 15, 4), signed(pose >> 4 & 15, 4), signed(pose >> 8 & 7, 3)
    q, w, h = pose >> 11 & 31, sprite.w, sprite.h
    total, rows = h + k, []
    for line in range(total - 1, -1, -1):
        if k >= 0:
            src = line if line <= q else max(q, line - k)
        else:
            src = line if line < q + 1 + k else line - k
        if src >= h:
            continue
        rows.append((line, src))
        if t and src == q + 1:                      # the uppermost leg row also fills the gap above it
            rows += [(line - i, src) for i in range(1, abs(t) + 1)]
    out = []
    for line, src in rows:
        dx = (s * (total - 1 - line)) >> 4
        for c in range(w):
            v = sprite.px[src][c]
            if v is None:
                continue
            row = line + ((t * (c - w // 2)) >> 4 if src <= q else 0)
            x = w - 1 - c - dx if flipx else c + dx
            out.append((x, total - 1 - row - total if flipy else row - total, v))
    return out


def draw_posed(canvas, sprite, cx, feet, pose=0, flipx=False, flipy=False):
    """Paints a posed sprite with its bottom centre at (cx, feet)."""
    for x, y, v in posed(sprite, pose, flipx, flipy):
        canvas.set(cx - sprite.w // 2 + x, feet + y, v)
    return canvas


class Anim:
    """Sprite animation; the anchor is the bottom centre of the frame. `split` is the lowest row of the upper body
    (see HARDWARE.md section 12, Pose); `head` is the distance from the feet line to the top of the head, for hats.
    `fixed`: colours that get the pixel values 1, 2, 3 .. of a sub-palette of their own, so that scripts can change them.
    `at` = (dx, n): where the picture is held or worn. Wearables: centre dx px right of the head's centre, n rows below its top;
    things in the hand: the grip is dx px right of the middle and n px above the lowest row.
    `strip`: a collection of any number of pictures of one size, each with a sub-palette of its own; the script picks one with
    the constants G_<name> (first row), R_<name> (rows per picture) and the table PAL_<name> (sub-palettes)."""

    def __init__(self, name, frames, tpf=6, mode=LOOP, split=31, head=None, fixed=None, at=(0, 0), strip=False):
        if isinstance(frames, Canvas):
            frames = [frames]
        w, h = frames[0].w, frames[0].h
        assert name.isupper() or "_" in name, name
        assert all(f.w == w and f.h == h for f in frames), f"{name}: frames differ in size"
        assert w % 8 == 0 and 8 <= w <= 56 and 1 <= h <= 64, f"{name}: size {w}x{h} not allowed"
        assert (strip or 1 <= len(frames) <= 16) and 1 <= tpf <= 32 and mode in (LOOP, ONCE, PINGPONG, HOLD), name
        n = max(len(f.colours()) for f in frames) if strip else len(set().union(*(f.colours() for f in frames)))
        assert n <= 15, f"{name}: {n} colours, 15 allowed"
        self.name, self.frames, self.tpf, self.mode, self.w, self.h = name, frames, tpf, mode, w, h
        assert 0 <= split <= 31, name
        self.split, self.head, self.fixed = split, h if head is None else head, tuple(fixed or ())
        assert -32 <= at[0] <= 31 and 0 <= at[1] <= 31, name
        self.at, self.strip, self.rigs = at, strip, [f.rig for f in frames] if frames[0].rig else None

    @property
    def rows(self):
        return len(self.frames) * self.h * self.w // 8


class TileSet:
    """Loose 8x8 tiles for scripts, numbered row by row; exported as T_<name>."""

    def __init__(self, name, canvas):
        assert canvas.w % 8 == 0 and canvas.h % 8 == 0, f"{name}: size must be a multiple of 8"
        self.name, self.canvas = name, canvas


class Scene:
    """One map, painted as a picture. Tile attributes are given as rectangles of tiles."""

    def __init__(self, name, map_id, tiles_w, tiles_h):
        self.name, self.map_id, self.tw, self.th = name, map_id, tiles_w, tiles_h
        self.back = Canvas(tiles_w * 8, tiles_h * 8)
        self.front = Canvas(tiles_w * 8, tiles_h * 8)
        self.solid, self.platform = set(), set()
        self.spots, self.bg, self.wrap = {}, {}, False

    def solid_rect(self, tx, ty, tw=1, th=1):
        self.solid |= {(x, y) for x in range(tx, tx + tw) for y in range(ty, ty + th)}

    def platform_rect(self, tx, ty, tw=1, th=1):
        self.platform |= {(x, y) for x in range(tx, tx + tw) for y in range(ty, ty + th)}

    def spot(self, name, x, y):
        self.spots[name] = (x, y)

    def picture(self):
        """Back and front together, for previews."""
        return self.back.copy().paste(self.front, 0, 0)


# --- files ------------------------------------------------------------------------
def write_png(path, rgb, scale=1):
    """rgb: rows of (r, g, b) tuples, None = transparent."""
    h, w = len(rgb), len(rgb[0])
    raw = bytearray()
    for r in rgb:
        line = b"".join((bytes(c) + b"\xff" if c is not None else b"\0\0\0\0") * scale for c in r)
        raw += (b"\0" + line) * scale

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    if os.path.dirname(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w * scale, h * scale, 8, 6, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b""))


def write_gif(path, frames, delays, scale=1, bg=0):
    """Animated GIF from canvases of equal size; delays in 1/30 s ticks. Transparent pixels show colour bg."""
    w, h = frames[0].w * scale, frames[0].h * scale
    out = bytearray(b"GIF89a" + struct.pack("<HHBBB", w, h, 0xF5, 0, 0))
    for c in P.RGB:
        out += bytes(c)
    out += b"\x21\xff\x0bNETSCAPE2.0\x03\x01\0\0\0"
    for fr, dl in zip(frames, delays):
        out += b"\x21\xf9\x04\x04" + struct.pack("<H", max(2, round(dl * 100 / 30))) + b"\0\0"
        out += b"\x2c" + struct.pack("<HHHHB", 0, 0, w, h, 0) + b"\x06"
        data = bytearray()
        for r in fr.px:
            line = bytes(v for c in r for v in [bg if c is None else c] * scale)
            data += line * scale
        # LZW, minimum code size 6
        codes, table, nbits, acc, nacc, prev = bytearray(), {bytes([i]): i for i in range(64)}, 7, 64, 7, b""
        nxt = 66

        def emit(code):
            nonlocal acc, nacc
            acc |= code << nacc
            nacc += nbits
            while nacc >= 8:
                codes.append(acc & 255)
                acc >>= 8
                nacc -= 8

        for v in data:
            cur = prev + bytes([v])
            if cur in table:
                prev = cur
                continue
            emit(table[prev])
            if nxt < 4096:
                table[cur] = nxt
                nxt += 1
                if nxt - 1 == 1 << nbits and nbits < 12:
                    nbits += 1
            else:
                emit(64)
                table, nbits, nxt = {bytes([i]): i for i in range(64)}, 7, 66
            prev = bytes([v])
        emit(table[prev])
        emit(65)
        if nacc:
            codes.append(acc & 255)
        for i in range(0, len(codes), 255):
            part = codes[i:i + 255]
            out += bytes([len(part)]) + part
        out += b"\0"
    out += b"\x3b"
    if os.path.dirname(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(out)


def sheet(anims, path, scale=4, width=200, bg=None):
    """Contact sheet: every animation with its name and all frames side by side."""
    bg = P.TAN if bg is None else bg
    place, x, y, lineh = [], 4, 4, 0
    for a in anims:
        need = max(len(a.name) * 4, len(a.frames) * (a.w + 2)) + 6
        if x + need > width and x > 4:
            x, y, lineh = 4, y + lineh + 4, 0
        place.append((a, x, y))
        x += need
        lineh = max(lineh, a.h + 8)
    c = Canvas(width, y + lineh + 4, bg)
    for a, x, y in place:
        c.text(x, y, a.name, P.UMBER)
        for i, f in enumerate(a.frames):
            c.paste(f, x + i * (a.w + 2), y + 7)
    c.save_png(path, scale)
    return c


def check_life_form(c):
    """A creature form phase: 8x4 pixels with at most 3 colours (1 = hue, 2 and 3 fixed)."""
    assert c.w == 8 and c.h == 4 and c.colours() <= {1, 2, 3}
