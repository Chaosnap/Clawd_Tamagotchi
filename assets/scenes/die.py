"""Inside the chip: a board for a ground, packages for houses, gauges for signposts."""
from palette import *  # noqa: F401,F403
from pixart import Scene
from scenes.outdoor import PCB, ground

SCENE = s = Scene("DIE", 10, 40, 12)
s.bg = {"mode": 4, "a": PINE | FOREST << 6, "b": WAT0, "c": 0}
c = s.back
ground(c, kind=PCB)


def package(x, y, w, h, core):
    """a chip that stands on its pins; w and h in tiles; the cores repeat"""
    W, H = w * 8, h * 8
    c.rect(x, y, W, H, COAL).hline(x, y, W, STEEL).vline(x, y, H, STEEL).vline(x + W - 1, y, H, INK).hline(x, y + H - 1, W, INK)
    for px in range(x, x + W, 8):
        for py in range(y, y + H, 8):
            if x < px < x + W - 8 and y < py < y + H - 8:
                c.rect(px, py, 8, 8, SLATE).rect(px + 1, py + 1, 6, 6, INK).rect(px + 2, py + 2, 4, 4, core).set(px + 2, py + 2, WHITE)
    for py in range(y + 8, y + H - 8, 8):
        c.rect(x, py + 3, 2, 2, SILVER).rect(x + W - 2, py + 3, 2, 2, SILVER)
    return c


def gauge(x):
    """post with a dark screen, x is a multiple of 8; the script draws the bar"""
    c.rect(x + 7, 64, 2, 16, STEEL).vline(x + 7, 64, 16, SILVER).rect(x, 40, 16, 24, SLATE).hline(x, 40, 16, SILVER).vline(x, 40, 24, STEEL).rect(x + 2, 43, 12, 18, INK).set(x + 13, 41, GLOW_G)
    return c


package(48, 32, 5, 6, GLOW_C), package(152, 24, 6, 7, GLOW_G)
for x in (104, 128, 208, 232):
    gauge(x)
# the Oracle's seat, x 264..303
package(264, 56, 6, 3, GLOW_Y)
# way back, x 8..23
c.rect(8, 40, 16, 40, STEEL).hline(8, 40, 16, FOG).vline(8, 40, 40, SILVER).rect(11, 43, 10, 37, DEEP)
for y in range(44, 80, 4):
    c.hline(12, y, 8, GLOW_C if y % 8 == 0 else TEAL)

s.solid_rect(0, 10, 40, 2)
for n, x in (("EXIT_L", 16), ("GAUGE0", 112), ("GAUGE1", 136), ("GAUGE2", 216), ("GAUGE3", 240), ("ORACLE", 256)):
    s.spot(n, x, 80)
s.spot("SEAT", 288, 56)
