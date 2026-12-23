"""The garden: house front, mailbox, bench, twelve plots, pond, beehive."""
from palette import *  # noqa: F401,F403
from pixart import Scene
from scenes.common import art
from scenes.outdoor import TILLED, bush, ground, grow, leaves, sign, trunk

SCENE = s = Scene("GARDEN", 5, 56, 12)
s.bg = {"mode": 1, "a": 80, "b": 21, "c": 0x8000 | MOSS | FOAM << 6}
c = s.back
ground(c)

# house, x 0..95; roof tiles repeat every 8 px and its edge every 16
c.rect(0, 32, 92, 48, CREAM).rect(0, 72, 92, 8, STEEL)
for x in range(0, 92, 16):
    c.rect(x, 72, 15, 3, SILVER).rect(x + 8, 76, 15, 3, SILVER).hline(x, 75, 16, SLATE).hline(x, 79, 16, SLATE)
c.rect(92, 72, 16, 8, None)
c.rect(0, 40, 92, 2, WOOD).hline(0, 40, 92, OAK).rect(88, 32, 4, 48, WOOD).vline(88, 32, 48, OAK).rect(56, 40, 3, 32, WOOD).vline(56, 40, 32, OAK)
for y in range(8, 36):
    edge = 72 + (y - 8)
    c.hline(0, y, edge, CRAB_D if y % 8 == 7 else CRAB_M)
    if y % 8 != 7:
        for x in range(4 if y // 8 % 2 else 0, edge, 8):
            c.set(x, y, CRAB_D)
            c.set(x + 1, y, CRAB)
    c.set(edge - 1, y, CRAB_D)
c.hline(0, 8, 72, CRAB_L).hline(0, 36, 100, UMBER).hline(0, 35, 99, CRAB_D)
c.rect(24, 0, 16, 14, CRAB_D).rect(24, 0, 16, 2, BARK)                                                                   # chimney
for y in (3, 6, 9, 12):
    c.hline(24, y, 16, WINE).set(27 + y % 4, y - 1, WINE).set(35 + y % 4, y - 1, WINE)
# window with a flower box, x 16..47: two equal halves
for x in (16, 32):
    c.rect(x, 48, 16, 16, WOOD).hline(x, 48, 16, OAK).rect(x + 2, 50, 12, 12, BUTTER).hline(x + 2, 55, 12, WOOD).rect(x + 2, 50, 4, 5, BLUSH)
c.rect(16, 64, 32, 5, BARK).hline(16, 64, 32, WOOD)
for x in range(16, 48, 8):
    c.paste(art("..r...p.", ".rYr.pyp", "S.r.S.p."), x, 61)
# door, x 64..79
c.rect(64, 48, 16, 32, WOOD).hline(64, 48, 16, OAK).rect(66, 50, 12, 30, TEAL).vline(66, 50, 30, FOAM).vline(72, 62, 16, SEA).rect(69, 52, 6, 6, BUTTER).vline(72, 52, 6, SEA).hline(69, 55, 6, SEA).rect(75, 65, 2, 3, GOLD).rect(64, 78, 16, 2, SILVER)
c.rect(82, 50, 4, 5, INK).rect(83, 51, 2, 3, GLOW_Y)
for y in (48, 64):                                                                                                       # ivy
    for x, dy in ((2, 0), (4, 5), (1, 9), (4, 13)):
        c.rect(x, y + dy, 3, 3, SAGE).set(x, y + dy, LEAF).set(x + 2, y + dy + 2, MOSS)

# mailbox, x 104..119
c.rect(111, 66, 2, 14, WOOD).vline(111, 66, 14, OAK).rect(105, 57, 13, 9, RED).hline(105, 57, 13, ROSE).rect(108, 60, 8, 1, WINE).hline(105, 65, 13, WINE).rect(116, 53, 1, 5, GOLD).rect(113, 53, 3, 3, GOLD)
# bench, x 120..143
c.rect(120, 66, 24, 2, OAK).rect(120, 69, 24, 2, OAK).rect(120, 73, 24, 2, TAN).hline(120, 75, 24, WOOD).rect(122, 64, 2, 16, BARK).rect(140, 64, 2, 16, BARK)
# plots
for i in range(12):
    c.paste(TILLED, 152 + 16 * i, 72)

# pond, x 352..399, lies in the grass: two ends and a middle that repeats
for px in range(48):
    d = min(px, 47 - px)
    e = (5, 4, 3, 2, 2, 1, 1, 1)[d] if d < 8 else 0 if d > 9 else 1
    for y in range(82 + e, 95 - e):
        c.set(352 + px, y, SEA if y in (82 + e, 94 - e) else WAT0)
for x in (360, 368, 376, 384):
    c.hline(x + 1, 85, 5, WAT2).hline(x + 2, 86, 3, WAT1).hline(x - 1, 90, 6, WAT1).hline(x + 1, 91, 3, WAT2)
c.rect(377, 84, 6, 1, SAGE).hline(377, 83, 6, LEAF).set(379, 82, BLUSH)
for x in (344, 400):                                                                                                      # reeds
    c.paste(art("..b.....", "..b...b.", "..b...b.", "..b...b.", "..S...b.", ".LS..LS.", ".LSL.LSL", "..SL..SL", "L.S.L.S.", "LSS.LSS.", ".SSS.SSS", ".MSM.MSM"), x, 70)
# beehive on a stand, x 408..423
c.paste(art("......GG........", "....YYYYYY......", "...GGGGGGGG.....", "..YYYYYYYYYY....", "..GGGGGGGGGG....", ".YYYYYYYYYYYY...", ".GGGGkkkkGGGG...", ".YYYYkkkkYYYY...", ".GGGGGGGGGGGG...", "wwwwwwwwwwwwww..", ".bb........bb...", ".bb........bb..."), 408, 68)
sign(c, 432)
trunk(c, 420, 40, 80)
leaves(c, 400, 16, 48, 32, LEAF, SAGE, MOSS, FOREST)
bush(c, 96)
grow(c, 3, 152 + 192, 448)

s.solid_rect(0, 10, 56, 2)
for n, x in (("HOUSE", 72), ("MAILBOX", 111), ("BENCH", 132), ("PLOT0", 160), ("POND", 376), ("HIVE", 415), ("SIGN", 438), ("EXIT_L", 72), ("EXIT_R", 443)):
    s.spot(n, x, 80)
s.spot("SMOKE", 32, 0)
