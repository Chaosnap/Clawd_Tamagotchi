"""The river: bank, jetty, a cut through the water down to its bed, reeds, Otto's side."""
from palette import *  # noqa: F401,F403
from pixart import Scene
from scenes.common import WATER, art
from scenes.outdoor import bush, ground, grow, leaves, sign, trunk

SCENE = s = Scene("RIVER", 7, 48, 16)
s.bg = {"mode": 1, "a": 88, "b": 21, "c": 0x8000 | MOSS | FOAM << 6}
c = s.back


def soil(x0, x1):
    ground(c, x0, x1)
    for y in range(96, 128, 8):
        for yy in range(8):
            for x in range(x0, x1):
                c.set(x, y + yy, c.get(x, 88 + yy))


soil(0, 96), soil(312, 384)
for x in range(96, 312, 32):                                                                      # water, x 96..311, surface at y = 88
    for xx in range(32):
        if x + xx < 312:
            for y in range(16):
                c.set(x + xx, 88 + y, WATER.get(xx, y))
            for y in range(104, 128):
                c.set(x + xx, y, WATER.get(xx, 8 + y % 8))
for x in range(96, 312, 16):                                                                      # bed
    c.paste(art("0000000000000000", "00000sss00000000", "0sssstttsss00000", "ssttttttttssssss", "tttt34ttttttottt", "ttt3323tttttttto", "tott33ttttottttt", "tttttttttttttttt"), x, 120)
for x in (128, 216, 280):                                                                         # water weed
    c.paste(art("0S0000S0", "0SS00SS0", "00S00S00", "0SS000S0", "0S000SS0", "0SS00S00", "00S00SS0", "0SS000S0"), x, 112).paste(art("0S0000S0", "0SS00SS0", "00S00S00", "0SS000S0", "0S000SS0"), x, 120)
for y in range(88, 120, 8):                                                                       # sides of the cut
    c.rect(94, y, 2, 8, UMBER).rect(312, y, 2, 8, UMBER)
# jetty, x 80..175
for x in range(80, 176, 8):
    c.rect(x, 80, 8, 3, OAK).hline(x, 80, 8, TAN).hline(x, 83, 8, BARK).vline(x + 7, 80, 3, WOOD)
for x in (104, 136, 168):
    c.rect(x, 84, 4, 36, WOOD).vline(x, 84, 36, OAK).rect(x, 74, 4, 6, WOOD).vline(x, 74, 6, OAK).hline(x, 74, 4, TAN)
# reeds by the far bank
for x in (296, 304):
    c.paste(art("..b.....", "..b...b.", "..b...b.", "..b...b.", "..S...b.", ".LS..LS.", ".LSL.LSL", "..SL..SL", "..S...S.", ".SS...S.", ".SS..SS.", "..S..S.."), x, 78)
trunk(c, 340, 40, 80), leaves(c, 320, 16, 48, 32, LEAF, SAGE, MOSS, FOREST)
trunk(c, 20, 40, 80), leaves(c, 0, 16, 48, 32, LEAF, SAGE, MOSS, FOREST)
sign(c, 56), bush(c, 360)
grow(c, 7, 0, 96, share=0.5), grow(c, 11, 312, 384, share=0.5)

s.solid_rect(0, 10, 12, 6), s.solid_rect(39, 10, 9, 6), s.solid_rect(12, 15, 27, 1), s.platform_rect(12, 10, 10, 1)
for n, x, y in (("JETTY", 164, 80), ("BOAT", 232, 90), ("REEDS", 300, 90), ("SIGN", 62, 80), ("EXIT_L", 5, 80), ("EXIT_R", 379, 80)):
    s.spot(n, x, y)
