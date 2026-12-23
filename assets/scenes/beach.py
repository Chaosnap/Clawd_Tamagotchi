"""The beach: driftwood, parasol, tide pool, lighthouse, open sea."""
from palette import *  # noqa: F401,F403
from pixart import Scene
from scenes.common import WATER, art
from scenes.outdoor import SANDY, ground

SCENE = s = Scene("BEACH", 9, 32, 12)
s.bg = {"mode": 1, "a": 80, "b": 21, "c": 0x8000 | FOAM | FOAM << 6}
SEA_HORIZON = [(9, 0) if not 60 <= i < 92 else (9, 9 + (3, 5, 7, 8, 8, 9, 10, 12, 13, 13, 12, 12, 11, 10, 10, 9, 8, 8, 9, 10, 10, 9, 8, 7, 6, 5, 5, 4, 3, 2, 1, 0)[i - 60]) for i in range(256)]
s.hills, s.look = SEA_HORIZON, {HILLN: (72, 126, 160), HILLF: (120, 150, 170)}


def shore(c, x0, x1, sea):
    """sand, and water right of x = sea"""
    ground(c, x0, sea, kind=SANDY)
    for x in range(sea, x1):
        for y in range(16):
            c.set(x, 80 + y, WATER.get(x % 32, y) if y else None)
    for y in range(1, 16):                                         # wet sand slopes into the water
        c.rect(sea - 8 + y // 2, 80 + y, 8 - y // 2, 1, OAK if y > 1 else SAND).set(sea - 8 + y // 2, 80 + y, SAND)
    return c


def lighthouse(c, x):
    """24 px wide, stripes repeat every 16 px; rocks at its foot"""
    for y in range(24, 80):
        k = (y - 24) // 28
        c.rect(x + 2 - k, y, 20 + 2 * k, 1, RED if y // 8 % 2 else PAPER).rect(x + 18 + k, y, 4, 1, WINE if y // 8 % 2 else FOG).set(x + 2 - k, y, ROSE if y // 8 % 2 else WHITE)
    c.rect(x, 21, 24, 3, SLATE).hline(x, 21, 24, STEEL).rect(x + 4, 10, 16, 11, DEEP).rect(x + 7, 11, 10, 9, GLOW_Y).vline(x + 11, 11, 9, BUTTER).vline(x + 12, 11, 9, BUTTER)
    c.poly([(x + 3, 10), (x + 20, 10), (x + 14, 4), (x + 9, 4)], RED).hline(x + 3, 10, 18, WINE).rect(x + 11, 1, 2, 3, STEEL)
    c.rect(x + 8, 64, 8, 16, WOOD).vline(x + 8, 64, 16, OAK).hline(x + 8, 64, 8, OAK).rect(x + 13, 72, 2, 2, GOLD).rect(x + 9, 40, 6, 6, DEEP).rect(x + 10, 41, 4, 4, GLOW_Y)
    for px in (x - 8, x + 24):
        c.paste(art("........", "...44...", "..4333..", ".433332.", "43333322", "33333222", "33332222", "33222222"), px, 72)
    return c


c = s.back
shore(c, 0, 256, 216)
lighthouse(c, 176)
# parasol and towel, x 64..95
c.poly([(68, 58), (91, 58), (86, 51), (80, 49), (73, 51)], RED)
for a, b in ((74, 78), (83, 87)):
    c.poly([(a, 58), (b, 58), (81, 49), (79, 49)], CREAM)
c.hline(67, 58, 26, WINE).vline(80, 59, 21, OAK).vline(79, 59, 21, WOOD).rect(80, 47, 1, 2, GOLD).rect(84, 78, 20, 2, TEAL)
for x in range(84, 104, 4):
    c.rect(x, 78, 2, 2, PAPER)
# driftwood, x 24..55
c.rect(24, 74, 32, 6, OAK).hline(24, 74, 32, TAN).hline(24, 79, 32, BARK).rect(24, 75, 4, 4, TAN).rect(25, 76, 2, 2, BARK).line(44, 74, 50, 67, OAK).line(45, 74, 51, 67, WOOD).hline(32, 76, 8, WOOD).hline(42, 77, 9, WOOD)
# tide pool, x 120..151: same tiles as the pond would need, in sand
for px in range(32):
    d = min(px, 31 - px)
    e = (5, 4, 3, 2, 2, 1, 1, 1)[d] if d < 8 else 0
    for y in range(82 + e, 94 - e):
        c.set(120 + px, y, OAK if y == 82 + e else WAT0)
c.hline(128, 86, 7, WAT2).hline(137, 90, 6, WAT1).rect(142, 86, 3, 2, CRAB_L).set(143, 85, CRAB_L).set(143, 88, CRAB_L).rect(131, 89, 2, 2, SAGE)
for x in (8, 112, 160):                                                                      # shells and pebbles
    c.paste(art("........", "........", "........", "........", "........", "..h.....", ".hrh..4.", ".rhr.433"), x, 72)

s.solid_rect(0, 10, 27, 2), s.solid_rect(27, 11, 5, 1)
for n, x in (("SHELLS", 14), ("DRIFTWOOD", 40), ("PARASOL", 80), ("POOL", 136), ("LIGHTHOUSE", 188), ("EXIT_L", 5)):
    s.spot(n, x, 80)
s.spot("LAMP", 188, 15)
