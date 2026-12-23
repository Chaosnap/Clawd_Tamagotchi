"""The electronics lab: round door, workbench, oscilloscope, glass tank, logic board."""
from palette import *  # noqa: F401,F403
from pixart import Scene
from scenes.common import art, checker, doorway, wall

SCENE = s = Scene("LAB", 3, 20, 12)
s.bg = {"mode": 0, "a": COAL}
c = s.back

wall(c, SLATE, y1=72, top=(SILVER, STEEL, COAL))
for x in range(0, 160, 32):
    c.vline(x, 5, 67, COAL).vline(x + 1, 5, 67, STEEL)
    for y in (12, 60):
        c.set(x + 4, y, SILVER).set(x + 28, y, SILVER)
c.hline(0, 36, 160, COAL).hline(0, 37, 160, STEEL)
c.rect(0, 64, 160, 8, COAL).hline(0, 64, 160, STEEL)
for x in range(0, 160, 8):
    c.rect(x, 67, 4, 3, GOLD).rect(x + 4, 67, 4, 3, INK).set(x, 69, COAL).set(x + 4, 67, GOLD)
checker(c, STEEL, SLATE, COAL)

# the round door, x 8..47, always locked at first
c.disc(28, 54, 23, COAL).disc(28, 54, 21, STEEL).disc(28, 54, 20, SILVER).disc(28, 55, 19, STEEL).disc(28, 54, 15, COAL).disc(28, 54, 14, SLATE).disc(28, 54, 7, COAL).disc(28, 54, 5, DEEP).disc(28, 54, 3, GLOW_C).set(27, 53, WHITE)
for dx, dy in ((0, -17), (12, -12), (17, 0), (12, 12), (-12, 12), (-17, 0), (-12, -12)):
    c.rect(28 + dx - 1, 54 + dy - 1, 2, 2, INK)
for dx, dy in ((0, -11), (10, 6), (-10, 6)):
    c.line(28 + dx // 2, 54 + dy // 2, 28 + dx, 54 + dy, SILVER)
c.rect(4, 74, 48, 6, COAL).hline(4, 74, 48, STEEL).rect(4, 78, 48, 2, INK)

# pegboard and workbench, x 56..95
c.rect(56, 14, 40, 20, OAK).frame(56, 14, 40, 20, WOOD)
for x in range(60, 94, 4):
    for y in range(18, 32, 4):
        c.set(x, y, WOOD)
c.paste(art("..33..", ".3..3.", ".3..3.", "..33..", "..RR..", "..RR..", "..RR..", "..RR..", "..RW.."), 60, 18)
c.paste(art("444...", "44444.", ".444..", "..bb..", "..bb..", "..bb..", "..bb..", "..bb.."), 69, 18)
c.paste(art("4....4", "44..44", ".4444.", "..44..", ".A..A.", "A....A", "A....A", "A....A", "B....B"), 78, 18)
c.paste(art(".CC.", "C..C", "C..C", "C..C", ".CC.", "..C.", ".C.."), 88, 18)
c.rect(54, 56, 44, 3, OAK).hline(54, 56, 44, TAN).hline(54, 59, 44, BARK).rect(56, 60, 3, 20, STEEL).rect(93, 60, 3, 20, STEEL).vline(56, 60, 20, SILVER).vline(93, 60, 20, SILVER)
c.rect(60, 62, 14, 16, RED).hline(60, 62, 14, ROSE).hline(60, 67, 14, WINE).hline(60, 72, 14, WINE).rect(65, 64, 4, 1, SILVER).rect(65, 69, 4, 1, SILVER).rect(65, 74, 4, 1, SILVER)
c.rect(58, 50, 9, 6, SLATE).hline(58, 50, 9, STEEL).rect(60, 52, 3, 2, GLOW_R).set(65, 53, GLOW_G).line(67, 53, 70, 49, COAL).rect(70, 46, 2, 5, ROSE)                              # soldering station
c.rect(73, 54, 10, 2, MOSS).set(75, 53, COAL).set(76, 53, COAL).set(79, 53, GOLD).set(81, 53, RED)                                                                                 # board in work
c.vline(90, 40, 16, STEEL).line(90, 40, 82, 36, STEEL).poly([(78, 36), (85, 36), (87, 41), (76, 41)], TEAL).hline(77, 41, 10, GLOW_Y)                                               # lamp

# oscilloscope on a trolley, x 100..119
c.rect(100, 42, 20, 14, TEAL).hline(100, 42, 20, FOAM).vline(100, 42, 14, FOAM).rect(102, 44, 11, 10, INK)
for x, y in enumerate((49, 47, 46, 46, 47, 49, 51, 52, 52)):
    c.set(103 + x, y, GLOW_G)
c.set(115, 45, WHITE).set(117, 45, GLOW_R).rect(115, 48, 3, 2, SEA).rect(115, 52, 3, 2, SEA)
c.rect(99, 56, 22, 2, SILVER).rect(101, 58, 2, 18, STEEL).rect(117, 58, 2, 18, STEEL).hline(103, 68, 14, STEEL).rect(104, 62, 10, 6, OAK).hline(104, 62, 10, TAN).rect(100, 76, 4, 4, INK).rect(116, 76, 4, 4, INK)

# glass tank, x 124..147: sand, water, a plant
c.rect(124, 44, 24, 22, DEEP).rect(125, 52, 22, 13, WAT0).hline(125, 52, 22, WAT3).rect(125, 60, 22, 5, TAN).hline(127, 59, 8, TAN).hline(125, 60, 5, SAND).hline(138, 60, 6, SAND)
c.vline(142, 54, 6, SAGE).set(141, 55, LEAF).set(143, 57, LEAF).set(129, 48, GOLD).set(129, 50, GOLD).set(130, 57, GOLD)
c.frame(123, 43, 26, 24, SILVER).hline(123, 43, 26, FOG).vline(126, 45, 6, PALE).vline(127, 45, 3, PALE)
c.rect(122, 67, 28, 2, STEEL).rect(124, 69, 3, 11, SLATE).rect(145, 69, 3, 11, SLATE).vline(124, 69, 11, STEEL).vline(145, 69, 11, STEEL).rect(130, 69, 12, 5, COAL).set(132, 71, GLOW_G).set(135, 71, GLOW_Y).set(138, 71, GLOW_R)

# logic board on the wall, x 104..151
c.rect(104, 8, 48, 26, FOREST).frame(104, 8, 48, 26, GOLD).rect(106, 10, 44, 22, MOSS)
c.hline(110, 14, 10, OAK).vline(119, 14, 5, OAK).hline(110, 26, 10, OAK).vline(119, 22, 5, OAK).hline(130, 20, 9, OAK)
c.rect(120, 16, 10, 9, COAL).rect(122, 18, 6, 5, SLATE).rect(107, 12, 4, 4, GLOW_Y).rect(107, 24, 4, 4, STEEL).disc(142, 20, 4, WINE).disc(142, 20, 3, GLOW_R).set(141, 19, WHITE)
doorway(c, 1, STEEL, SILVER, INK)

s.keep = {(13, 4), (18, 4)}
s.solid_rect(0, 10, 20, 2)
for n, x in (("BENCH", 76), ("SCOPE", 110), ("TANK", 136), ("BOARD", 128), ("ROUND", 28), ("DOOR_R", 154)):
    s.spot(n, x, 80)
