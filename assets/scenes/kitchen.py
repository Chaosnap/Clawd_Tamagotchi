"""The kitchen: tiles, copper pots, a stove, a table for two."""
from palette import *  # noqa: F401,F403
from pixart import Scene
from scenes.common import art, checker, doorway, wall

SCENE = s = Scene("KITCHEN", 2, 20, 12)
s.bg = {"mode": 1, "a": 47, "b": 60, "c": 0}
c = s.back

wall(c, SEA, y1=72, top=(OAK, WOOD, BARK))
for x in range(0, 160, 16):
    for y in range(8, 40, 16):
        c.set(x + 4, y + 4, TEAL).set(x + 12, y + 12, TEAL).set(x + 5, y + 4, DEEP)
c.rect(0, 40, 160, 32, SAND).hline(0, 40, 160, CREAM).hline(0, 41, 160, TEAL)
for y in range(48, 72, 8):
    c.hline(0, y, 160, TAN)
for x in range(0, 160, 8):
    c.vline(x, 42, 30, TAN)
c.hline(0, 70, 160, OAK).hline(0, 71, 160, BARK)
checker(c, SAND, TAN, OAK)

# fridge, x 16..39
c.rect(16, 24, 24, 54, FOG).vline(16, 24, 54, WHITE).hline(16, 24, 24, WHITE).vline(39, 24, 54, STEEL).rect(17, 78, 4, 2, COAL).rect(35, 78, 4, 2, COAL)
c.hline(16, 42, 24, STEEL).hline(16, 43, 24, WHITE).rect(34, 30, 2, 8, STEEL).rect(34, 48, 2, 12, STEEL)
c.rect(20, 28, 5, 5, BUTTER).hline(21, 30, 3, CRAB).rect(27, 32, 3, 3, RED).rect(20, 48, 8, 7, PAPER).set(22, 50, CRAB).set(25, 50, CRAB).hline(22, 52, 4, SAGE).rect(22, 58, 3, 3, TEAL)

# window over the sink, x 48..79
c.rect(48, 12, 32, 24, CREAM).hline(48, 35, 32, OAK).rect(50, 14, 28, 19, None).rect(63, 14, 2, 19, CREAM).hline(50, 23, 28, CREAM)
for x in range(48, 80, 4):
    c.rect(x, 12, 2, 6, RED).rect(x + 2, 12, 2, 6, PAPER).set(x, 18, RED).set(x + 1, 18, RED)

# worktop with sink, x 40..79, then the stove, x 80..103
c.rect(40, 56, 40, 3, SILVER).hline(40, 56, 40, WHITE).hline(40, 59, 40, STEEL)
c.rect(40, 60, 40, 18, OAK).hline(40, 60, 40, BARK).rect(40, 78, 40, 2, UMBER)
for x in (40, 60):
    c.rect(x + 2, 62, 16, 14, TAN).frame(x + 2, 62, 16, 14, WOOD).rect(x + 14, 68, 2, 3, GOLD)
c.rect(52, 57, 16, 2, STEEL).rect(59, 48, 2, 8, SILVER).hline(59, 48, 6, SILVER).vline(64, 48, 3, SILVER).set(64, 53, PALE).set(64, 55, PALE)
c.rect(72, 50, 6, 6, CRAB).hline(72, 50, 6, CRAB_L).rect(73, 47, 1, 3, WOOD).rect(75, 46, 1, 4, OAK).rect(76, 47, 1, 3, WOOD)
c.rect(80, 56, 24, 24, COAL).hline(80, 56, 24, STEEL).hline(80, 57, 24, SLATE).rect(80, 58, 24, 5, SLATE).rect(83, 66, 18, 10, INK).rect(84, 67, 16, 8, WINE).hline(86, 73, 12, GLOW_R).hline(87, 72, 4, GLOW_Y).hline(94, 72, 3, GLOW_Y).hline(83, 64, 18, STEEL)
for x in (83, 88, 93, 98):
    c.rect(x, 59, 2, 2, FOG)
c.rect(84, 55, 6, 1, INK).rect(94, 55, 6, 1, INK)
c.rect(93, 48, 9, 7, CRAB_M).hline(93, 48, 9, OAK).hline(92, 47, 11, STEEL).set(97, 46, COAL).vline(93, 49, 6, OAK)          # copper pot
c.poly([(86, 30), (97, 30), (103, 38), (80, 38)], STEEL).hline(80, 38, 24, SILVER).rect(88, 5, 8, 25, SLATE).vline(88, 5, 25, STEEL)
# pans on a rail
c.hline(104, 18, 32, STEEL).hline(104, 17, 32, SILVER)
for x, r in ((108, 3), (118, 4), (129, 3)):
    c.vline(x, 18, 5, STEEL).disc(x, 25 + r // 4, r, CRAB_M).disc(x - 1, 24, r - 2, OAK)

# table, x 108..143, with a cloth and fruit
c.rect(106, 60, 38, 3, CREAM).hline(106, 60, 38, PAPER)
for x in range(106, 144, 4):
    c.rect(x, 63, 2, 3, RED).rect(x + 2, 63, 2, 3, CREAM)
c.rect(110, 66, 3, 14, WOOD).rect(137, 66, 3, 14, WOOD).vline(110, 66, 14, OAK).vline(137, 66, 14, OAK)
c.rect(119, 56, 12, 4, TEAL).hline(119, 56, 12, FOAM).rect(121, 53, 4, 3, RED).set(121, 53, ROSE).rect(125, 52, 4, 4, GOLD).set(125, 52, LEMON).rect(123, 51, 3, 2, SAGE)
c.vline(124, 5, 24, BARK).poly([(120, 29), (128, 29), (132, 35), (116, 35)], CRAB).hline(116, 35, 17, CRAB_D).hline(121, 36, 7, GLOW_Y)

doorway(c, 0, WOOD, OAK, UMBER)
# door to the garden with a pane
c.rect(148, 36, 12, 44, BARK).rect(150, 38, 10, 42, WOOD).vline(150, 38, 42, OAK).rect(152, 42, 6, 14, None).hline(152, 48, 6, WOOD).rect(152, 60, 6, 14, OAK).rect(151, 58, 1, 3, GOLD).hline(148, 36, 12, OAK)

s.keep = {(15, 0)}
s.solid_rect(0, 10, 20, 2)
for n, x in (("STOVE", 92), ("FRIDGE", 28), ("TABLE", 124), ("SINK", 60), ("WINDOW", 64), ("DOOR_L", 6), ("DOOR_R", 153)):
    s.spot(n, x, 80)
