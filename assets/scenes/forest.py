"""The forest: old oaks and firs, Pagu's shop in a root, the owl's tree, the mouth of the mine. The far trees are the skyline table of the compositor."""
import random

from palette import *  # noqa: F401,F403
from pixart import Scene
from scenes.common import art
from scenes.outdoor import bush, ground, grow, leaves, pine, sign, trunk

SCENE = s = Scene("FOREST", 6, 96, 12)
s.bg = {"mode": 1, "a": 80, "b": 21, "c": 0x8000 | FOREST | SAGE << 6}
c = s.back


def _firs(seed, base, spread, width):
    """tops of fir trees, one entry per 2 px, 256 entries that join at the ends"""
    r, out, i = random.Random(seed), [0] * 256, 0
    while i < 256:
        w, top = r.randrange(width, width + 5), base + r.randrange(spread)
        for k in range(-w, w + 1):
            j = (i + k) % 256
            out[j] = max(out[j], top - abs(k) * 5 // 2 - (abs(k) % 2) * 2, base - 16)
        i += w * 3 // 2
    return out


s.hills = list(zip(_firs(4, 34, 12, 4), _firs(9, 50, 16, 5)))
ground(c)


def oak(x, top=16, w=48, h=32):
    """x and top are multiples of 16, so that all canopies are made of the same tiles"""
    trunk(c, x + w // 2 - 4, top + h - 8, 80)
    leaves(c, x, top, w, h, LEAF, SAGE, MOSS, FOREST)


pine(c, 0, 24), oak(48), pine(c, 128, 24), pine(c, 160, 40)

# the shop: a root as big as a house, x 192..239 and its feet; bark repeats every 8 px
for y in range(24, 80):
    c.rect(192, y, 48, 1, WOOD).rect(236, y, 4, 1, BARK).rect(192, y, 2, 1, OAK)
    if y % 8 in (1, 2, 3, 4):
        for x in range(192, 240, 8):
            c.set(x + 5 - (y % 8 > 2), y, BARK)
for y in range(56, 80):
    k = max(0, y - 64) ** 2 // 16
    c.rect(192 - k, y, k + 1, 1, WOOD).rect(192 - k, y, 2, 1, OAK).rect(239, y, k + 1, 1, BARK)
leaves(c, 176, 0, 80, 32, LEAF, SAGE, MOSS, FOREST)
c.rect(208, 48, 16, 32, UMBER).rect(210, 49, 12, 31, RED).hline(208, 48, 2, WOOD).hline(222, 48, 2, WOOD).vline(216, 49, 31, WINE).vline(210, 50, 30, ROSE).disc(215, 54, 2, BUTTER).rect(219, 65, 2, 2, GOLD).rect(208, 78, 16, 2, OAK)
c.rect(192, 48, 8, 8, UMBER).rect(193, 49, 6, 6, GLOW_Y).vline(196, 49, 6, UMBER).hline(193, 52, 6, UMBER)
c.rect(225, 48, 6, 7, RED).rect(226, 49, 4, 4, GLOW_Y).hline(225, 48, 6, WINE).set(228, 47, INK)
c.rect(208, 32, 16, 8, TAN).hline(208, 39, 16, OAK).paste(art("...666...", "66666666.", ".66666.66", "..666...."), 211, 34)

oak(272), pine(c, 328, 24)
c.rect(312, 72, 14, 8, WOOD).rect(312, 72, 14, 2, TAN).hline(315, 73, 8, OAK).vline(324, 74, 6, BARK).vline(312, 74, 6, OAK).hline(312, 79, 15, BARK)     # stump

oak(368), oak(416, 0, 80, 48), pine(c, 504, 24)
c.rect(452, 43, 8, 5, UMBER).rect(453, 42, 6, 6, INK).rect(448, 48, 16, 2, OAK).hline(448, 50, 16, BARK)                                                  # the owl's hole

# mouth of the mine: rock in steps of whole tiles, x 552..623
ROCKFACE = art("4333333233433342", "3333332333333323", "3333323333333332", "2333233323333233", "3222333332223333", "4333333343333334", "3333333333333333", "3333333233333333")
STEPS = {24: (576, 40), 32: (568, 56), 40: (568, 56), 48: (560, 64), 56: (560, 64), 64: (552, 72), 72: (552, 72)}
for y0, (x0, w) in STEPS.items():
    for y in range(y0, y0 + 8):
        for x in range(x0, x0 + w):
            c.set(x, y, ROCKFACE.get(x % 16, y % 8))
    for k in range(8):
        cut = (2, 1, 1, 0, 0, 0, 0, 1)[k]
        c.rect(x0, y0 + k, cut, 1, None).rect(x0 + cut, y0 + k, 2, 1, SILVER).rect(x0 + w - cut, y0 + k, cut, 1, None).rect(x0 + w - cut - 3, y0 + k, 3, 1, SLATE)
c.rect(576, 52, 24, 28, INK).rect(568, 48, 40, 4, OAK).hline(568, 48, 40, TAN).hline(568, 51, 40, BARK).rect(572, 52, 4, 28, WOOD).rect(600, 52, 4, 28, WOOD).vline(572, 52, 28, OAK).vline(600, 52, 28, OAK)
c.hline(576, 78, 24, STEEL)
for x in range(577, 600, 8):
    c.rect(x, 79, 4, 1, BARK)
c.vline(587, 52, 4, STEEL).rect(584, 56, 7, 5, COAL).rect(585, 57, 5, 3, GLOW_Y)

oak(640), pine(c, 688, 24), oak(720)
sign(c, 112), sign(c, 536)
for x in (32, 256, 352, 488, 672):
    bush(c, x)
grow(c, 5, 0, 768, share=0.4)

s.solid_rect(0, 10, 96, 2)
for n, x in (("SHOPDOOR", 216), ("MINE", 588), ("OWLTREE", 456), ("STUMP", 319), ("SIGN", 118), ("EXIT_L", 5), ("EXIT_R", 763)):
    s.spot(n, x, 80)
s.spot("PERCH", 456, 48)
