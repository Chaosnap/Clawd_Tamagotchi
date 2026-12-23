"""Ground, trees and circuit pieces. Everything here is drawn on the 8-pixel grid so that the same tiles come back everywhere."""
from pixart import Canvas, TileSet
from palette import *  # noqa: F401,F403
from scenes.common import art, row

FEET = 80                       # people stand on this line


# ---- ground, 16 px deep, repeats every 32 px: grass, sand, circuit board; with left and right ends for gaps
def _grass():
    c = Canvas(32, 16, BARK)
    c.hline(0, 0, 32, LEAF).rect(0, 1, 32, 2, SAGE).hline(0, 3, 32, MOSS)
    for x, n in ((1, 2), (5, 1), (8, 3), (12, 1), (15, 2), (19, 1), (22, 3), (26, 2), (30, 1)):
        c.vline(x, 3, n, SAGE).vline(x + 1, 4, n, MOSS)
    for x in (3, 11, 17, 24, 28):
        c.set(x, 0, MINT)
    for x, y, k in ((4, 8, WOOD), (5, 8, WOOD), (13, 10, WOOD), (20, 7, UMBER), (21, 7, UMBER), (27, 9, WOOD), (9, 12, UMBER), (10, 12, UMBER), (17, 13, WOOD), (24, 13, UMBER), (30, 14, WOOD), (2, 14, UMBER)):
        c.set(x, y, k)
    c.rect(6, 13, 3, 2, OAK).hline(6, 13, 2, TAN).rect(22, 11, 2, 1, OAK)
    return c


def _sand():
    c = Canvas(32, 16, TAN)
    c.hline(0, 0, 32, CREAM).rect(0, 1, 32, 2, SAND)
    for x, y, n in ((0, 3, 5), (9, 3, 7), (20, 3, 6), (29, 3, 3), (3, 6, 4), (15, 7, 5), (25, 6, 3), (8, 10, 5), (21, 11, 6)):
        c.hline(x, y, n, SAND)
    for x, y in ((6, 9), (18, 5), (12, 12), (27, 9), (30, 13), (2, 12)):
        c.set(x, y, OAK)
    return c


def _pcb():
    c = Canvas(32, 16, FOREST)
    c.hline(0, 0, 32, GOLD).hline(0, 1, 32, OCHRE).hline(0, 2, 32, MOSS)
    c.hline(0, 6, 12, OAK).line(12, 6, 15, 9, OAK).hline(15, 9, 17, OAK).hline(4, 12, 28, SAGE).hline(0, 12, 2, SAGE)
    for x, y in ((3, 6), (22, 9), (28, 5), (8, 12)):
        c.rect(x - 1, y - 1, 3, 3, GOLD).set(x, y, INK)
    return c


def _ends(top, edge, dark):
    """left and right end pieces of a strip of ground"""
    c = Canvas(16, 16).paste(top.crop(0, 0, 8, 16), 0, 0).paste(top.crop(24, 0, 8, 16), 8, 0)
    c.vline(0, 1, 15, edge).vline(1, 4, 12, dark).vline(15, 1, 15, edge).vline(14, 4, 12, dark)
    for x in (0, 15):
        c.set(x, 0, None)
    return c


_G, _S, _P = _grass(), _sand(), _pcb()
GROUND = row(_G, _ends(_G, MOSS, UMBER))
SANDY = row(_S, _ends(_S, SAND, OAK))
PCB = _P
TILLED = art("................", "................", "................", "................", "................", "...w....w...w...", "..bwb..bwwbbbb..", ".bbbbbbbbbbbbbb.")


def ground(c, x0=0, x1=None, y=FEET, kind=_G, deep=None):
    """fills x0..x1 with ground whose pattern is tied to the grid"""
    x1 = c.w if x1 is None else x1
    for x in range(x0 // 32 * 32, x1, 32):
        for xx in range(max(x, x0), min(x + 32, x1)):
            for yy in range(y, c.h):
                c.set(xx, yy, kind.get(xx - x, min(yy - y, 15)) if yy < y + 16 else deep)
    return c


# ---- plants for scenes
_PUFFS = ((3, 2, 4.6), (11, 4, 5.4), (5, 9, 5.2), (14, 12, 4.4), (0, 14, 4.2), (9, 15, 4.8))      # x, y, radius in a square of 16 x 16 that repeats


def _leaf(px, py):
    """0 light .. 3 deep: clumps of leaves lit from the upper left, lower ones in front"""
    v = 3
    for cx, cy, r in _PUFFS:
        dx, dy = (px - cx + 8) % 16 - 8, (py - cy + 8) % 16 - 8
        d = dx * dx + dy * dy
        if d <= r * r:
            k = dx + dy * 1.6
            v = 0 if k < -r * 0.75 and d < r * r * 0.8 else 1 if k < r * 0.55 else 2
    return v


def leaves(c, x, y, w, h, light, mid, dark, deep):
    """A canopy of tiles: corners, edges and a texture that repeats every 16 px; w and h are multiples of 8, at least 24 x 16."""
    def inside(px, py):
        dx = min(px, w - 1 - px)
        round_ = (10, 7, 5, 3, 2, 1, 1, 0)
        top = max((2, 1, 0, 0, 0, 1, 2, 3)[px % 8], round_[dx] if dx < 8 else 0)
        bot = max((0, 0, 1, 2, 3, 3, 2, 1)[px % 8], round_[dx] if dx < 8 else 0)
        return py >= top and py < h - bot and dx >= (1, 0, 0, 0, 1, 2, 3, 2)[py % 8]
    for py in range(h):
        for px in range(w):
            if inside(px, py):
                v = _leaf(x + px, y + py)
                if py > h - 6:
                    v = min(3, v + 1)
                if not inside(px, py - 2) or not inside(px - 1, py) and px < w / 2:
                    v = 0
                c.set(x + px, y + py, (light, mid, dark, deep)[v])
    return c


def trunk(c, x, y0, y1, w=8, light=OAK, mid=WOOD, dark=BARK):
    """bark repeats every 8 px; the foot spreads"""
    c.rect(x, y0, w, y1 - y0, mid).rect(x + w - 3, y0, 3, y1 - y0, dark).vline(x, y0, y1 - y0, light)
    for y in range(y0 // 8 * 8, y1, 8):
        for dx, dy in ((2, 2), (3, 3), (4, 6)):
            if y0 <= y + dy < y1:
                c.set(x + dx % w, y + dy, dark)
    c.rect(x - 2, y1 - 2, w + 4, 2, mid).hline(x - 3, y1 - 1, w + 6, dark).set(x - 1, y1 - 3, light).set(x + w, y1 - 3, dark)
    return c


def pine(c, x, top, y1=FEET, light=MOSS, mid=FOREST, dark=PINE):
    """A fir, 32 px wide; every storey is 16 px high and the same. y1 - top - 8 is a multiple of 16."""
    mx = x + 16
    for n, y in enumerate(range(top, y1 - 8, 16)):
        for r in range(16):
            half = r * 13 // 15 + (2 if n or r > 12 else 0) + (1 if r % 4 == 3 else 0)
            for px in range(mx - half, mx + half):
                k = (px - mx + r * 2) % 7
                v = light if px < mx + half // 3 and k < 3 and r % 4 < 3 or px < mx - half + 2 else dark if r > 13 or px > mx + half - 4 or k == 6 else mid
                c.set(px, y + r, v)
    c.rect(mx - 2, y1 - 8, 4, 8, BARK).vline(mx - 2, y1 - 8, 8, WOOD).hline(mx - 3, y1 - 1, 6, UMBER)
    return c


def bush(c, x, y=FEET, light=LEAF, mid=SAGE, dark=MOSS):
    c.paste(art("......LLL.......", "...LLLSSSLL.....", "..LSSSSLLSSLLL..", ".LSSLLSSSSSSSSL.", ".SSLSSSSMSSLLSS.", "SSSSSMSSSMSSSSSM", "SMSSSSMMSSSSMSMM", "MMMSSMMMMSMMMMMM").recolor({LEAF: light, SAGE: mid, MOSS: dark}), x, y - 8)
    return c


FLOWERS = [art("........", "........", ".r......", "rYr..p..", ".r..pYp.", ".S.S.p..", ".SS..S.S", "S.S.SS.S"), art("........", "........", "..A.....", ".AyA..v.", "..A..vYv", ".LS...v.", "..SL.LS.", "S.S.L.S."),
           art("........", "........", "........", "........", "L..L...L", "SL.S.L.S", ".S.SLS.S", "S.SSS.SS"), art("........", "........", "........", "...L....", ".L..S.L.", "..S.S.S.", "L.SS.SS.", ".SSSSS.S")]


def grow(c, seed, x0, x1, y=FEET, share=0.4, kinds=(2, 3, 2, 3, 0, 1)):
    """tufts and flowers on the ground, one tile each"""
    import random
    r = random.Random(seed)
    for x in range(x0, x1, 8):
        if r.random() < share and all(c.get(x + i, y - 1) is None for i in range(8)):
            c.paste(FLOWERS[r.choice(kinds)], x, y - 8)
    return c


def sign(c, x, arrow=1, y=FEET):
    """signpost, 16 x 24"""
    c.rect(x + 7, y - 14, 2, 14, WOOD).vline(x + 7, y - 14, 14, OAK)
    p = art("ooooooooooooo...", "ottttttttttttb..", "otbtttttbbtttob.", "otbbbbbbbbbbttob", "otbtttttbbtttob.", "ottttttttttttb..", "bbbbbbbbbbbbb...")
    c.paste(p if arrow > 0 else p.flipped(), x, y - 20)
    return c


# ---- pieces of the circuit puzzle, 8 x 8. A wire cell is 2 x 2 tiles; every quadrant exists with and without its two arms:
# number = quadrant * 4 + (arm to the side) + 2 * (arm up or down); quadrants: top left, top right, bottom left, bottom right
def _wire():
    out = []
    for q in range(4):
        right, low = q & 1, q >> 1
        for arms in range(4):
            c = Canvas(8, 8, FOREST)
            c.set(0 if not right else 7, 0 if not low else 7, MOSS)
            y, x = 6 if not low else 0, 6 if not right else 0
            if arms & 1:
                c.rect(0, y, 8, 2, STEEL).hline(0, y if low == 0 else y + 1, 8, SILVER if low == 0 else SLATE)
            if arms & 2:
                c.rect(x, 0, 2, 8, STEEL).vline(x if right == 0 else x + 1, 0, 8, SILVER if right == 0 else SLATE)
            if arms:
                c.rect(x, y, 2, 2, STEEL)
            out.append(c)
    return row(*out)


def _gate(body):
    c = Canvas(16, 16, FOREST)
    return c.paste(body, 0, 0)


GATES = [
    art("................", "................", "....kkkkkk......", "....k5555kkk....", "3333k555555kk...", "3333k5555555k...", "....k5k55k55k...", "....kk5k5k555333", "....kk5k5k555333", "....kkkk5k55k...", "3333kk5k5k55k...", "3333kk5k5k5kk...", "....k55555kk....", "....kkkkkk......", "................", "................"),   # AND
    art("................", "................", "...kkkkkk.......", "....k5555kkk....", "3333.k55555kk...", "3333.k5555555k..", ".....k5kkk55555k", ".....k5k5k555333", ".....k5k5k555333", ".....k5kkk55555k", "3333.k5555555k..", "3333.k55555kk...", "....k5555kkk....", "...kkkkkk.......", "................", "................"),   # OR
    art("................", "................", "....kk..........", "....k5kk........", "....k555kk......", "....k55555kk....", "....k5555555k.kk", "3333k555k5555k!k", "3333k555k5555k!k", "....k5555555k.kk", "....k55555kk....", "....k555kk......", "....k5kk........", "....kk..........", "................", "................"),   # NOT
    art("................", "................", ".kk.kkkkkk......", "..kk.k5555kkk...", "3333k.k55555kk..", "3333k.k5555555k.", "...k5.k5k5k5555k", "...k5.k55k555333", "...k5.k55k555333", "...k5.k5k5k5555k", "3333k.k5555555k.", "3333k.k55555kk..", "..kk.k5555kkk...", ".kk.kkkkkk......", "................", "................"),   # XOR
    art("................", "................", "..kkkkkkkkkk....", "..k44444444k....", "..k4kkkkkk4k....", "..k4k5555k4k....", "..k4k5555k4k....", "..k4k5555k433333", "..k4kkkkkk433333", "..k4k2222k4k....", "..k4k2222k4k....", "..k4kkkkkk4k....", "..k44444444k....", "..kkkkkkkkkk....", "................", "................"),   # switch
    art("................", ".....kkkkkk.....", "...kk555555kk...", "..k5555555555k..", "..k5665555555k..", ".k556655555555k.", ".k556555555555k.", "3355555555555533", "3355555555555533", ".k555555555555k.", ".k555555555555k.", "..k5555555555k..", "..k5555555555k..", "...kk555555kk...", ".....kkkkkk.....", "................"),   # lamp
]
WIRE = _wire()
GATE = row(*[_gate(g) for g in GATES])

TILES = [TileSet("GROUND", GROUND), TileSet("SANDY", SANDY), TileSet("PCB", PCB), TileSet("TILLED", TILLED), TileSet("WIRE", WIRE), TileSet("GATE", GATE)]
