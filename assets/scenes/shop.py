"""Pagu's shop in the root of an old tree: shelves, tea corner, a corner for magic."""
from palette import *  # noqa: F401,F403
from pixart import Scene
from scenes.common import art, books, doorway, planks, wall

SCENE = s = Scene("SHOP", 4, 20, 12)
s.bg = {"mode": 0, "a": UMBER}
c = s.back

wall(c, BARK, y1=72, top=(WOOD, UMBER, INK))
for x in range(0, 160, 16):                                   # inside of a tree: grain of the wood
    c.vline(x + 2, 5, 67, UMBER).vline(x + 9, 5, 30, UMBER).vline(x + 10, 35, 37, UMBER).vline(x + 6, 24, 9, WOOD).vline(x + 13, 40, 12, WOOD)
planks(c, OAK, WOOD, BARK)

# shelves full of things, x 16..63
c.rect(14, 18, 52, 62, UMBER).rect(16, 20, 48, 58, NIGHT).vline(14, 18, 62, OAK).hline(14, 18, 52, OAK).vline(65, 18, 62, INK)
for y in (32, 46, 60, 74):
    c.rect(15, y, 50, 2, WOOD).hline(15, y, 50, OAK)


def jar(x, y, col, light):
    c.rect(x, y - 6, 6, 6, col).hline(x, y - 6, 6, light).rect(x + 1, y - 8, 4, 2, OAK).set(x + 1, y - 4, light)


for x, a, b in ((17, RED, ROSE), (25, GOLD, LEMON), (33, SAGE, LEAF)):
    jar(x, 32, a, b)
c.paste(art("..5..", "..5..", ".5g5.", "5gvg5", "5ggg5", "55555"), 42, 26).paste(art("..5..", "..5..", ".5~5.", "5~6~5", "5~~~5", "55555"), 49, 26).paste(art("..5..", ".5*5.", "5***5", "5*6*5", ".555."), 57, 27)
books(c, 17, 35, 20, 10, 5, (PLUM, TEAL, WINE, OCHRE, BLUE))
c.rect(40, 38, 10, 8, TAN).hline(40, 38, 10, SAND).vline(44, 38, 8, RED).hline(40, 41, 10, RED).rect(52, 41, 9, 5, OAK).hline(52, 41, 9, TAN).vline(56, 41, 5, WINE)
jar(17, 60, AZURE, PALE), jar(25, 60, CRAB, CRAB_L)
c.disc(37, 56, 3, GOLD).hline(34, 59, 7, OCHRE).set(36, 54, LEMON).rect(44, 53, 5, 7, CREAM).set(46, 56, CRAB).rect(51, 50, 11, 10, WOOD).rect(52, 51, 9, 6, DEEP).set(54, 53, GLOW_Y).set(57, 55, GLOW_C)
c.rect(17, 66, 13, 8, OAK).hline(17, 66, 13, TAN).hline(17, 70, 13, BARK).rect(33, 67, 8, 7, STEEL).hline(33, 67, 8, SILVER).rect(44, 64, 7, 10, SAGE).hline(44, 64, 7, LEAF).rect(53, 68, 9, 6, CRAB_M).hline(53, 68, 9, CRAB)

# tea corner, x 72..95
c.rect(72, 60, 22, 2, OAK).hline(72, 60, 22, TAN).rect(82, 62, 3, 16, WOOD).rect(78, 78, 11, 2, BARK).vline(82, 62, 16, OAK)
c.paste(art(".....66....", "...6pppp...", "6.6pppppp6.", "666aapaap6.", ".66pppppp6.", "...666666.."), 74, 54).paste(art("6666.", "66666", "666.."), 87, 57)
c.vline(83, 5, 14, INK).poly([(78, 19), (89, 19), (91, 24), (89, 30), (78, 30), (76, 24)], RED).hline(78, 19, 11, WINE).hline(78, 30, 11, WINE).rect(80, 22, 7, 6, GLOW_Y).set(83, 31, GOLD).set(83, 32, GOLD)

# magic corner over the counter: hat, crystal ball, stars on strings
c.rect(102, 34, 44, 2, WOOD).hline(102, 34, 44, OAK)
c.paste(art("......BB....", "....BBBB....", "....BYBBB...", "...BBBBB....", "...BB6BBB...", "..BBBBBYB...", "..NNNNNNN...", "AAAAAAAAAAA."), 103, 26)
c.disc(124, 28, 4, GRAPE).disc(124, 28, 3, LILAC).set(123, 26, WHITE).set(125, 29, GLOW_C).rect(120, 32, 9, 2, GOLD)
books(c, 133, 25, 11, 9, 2, (PLUM, NAVY, WINE))
for x, y in ((108, 12), (118, 17), (130, 11), (142, 16)):
    c.vline(x, 5, y - 5, INK).set(x, y, LEMON).hline(x - 1, y + 1, 3, GLOW_Y).set(x, y + 2, LEMON)

# counter, x 100..151
c.rect(98, 54, 52, 4, OAK).hline(98, 54, 52, SAND).hline(98, 57, 52, BARK).rect(100, 58, 48, 22, WOOD).hline(100, 58, 48, UMBER)
for x in range(100, 148, 12):
    c.rect(x + 1, 61, 10, 15, OAK).frame(x + 1, 61, 10, 15, BARK)
c.hline(100, 78, 48, UMBER).hline(100, 79, 48, UMBER)
c.rect(136, 44, 12, 10, GOLD).hline(136, 44, 12, LEMON).rect(138, 46, 8, 3, DEEP).set(140, 47, GLOW_G).set(142, 47, GLOW_G).rect(138, 51, 8, 1, OCHRE).rect(104, 50, 5, 4, GOLD).set(106, 49, LEMON).hline(103, 53, 7, OCHRE)     # till, bell

doorway(c, 0, WOOD, OAK, INK)
s.keep = {(10, 0), (13, 0), (14, 0), (16, 0), (17, 0), (10, 4), (10, 6)}
s.solid_rect(0, 10, 20, 2)
for n, x in (("COUNTER", 92), ("SHELF", 40), ("TEA", 82), ("MAGIC", 124), ("DOOR_L", 6)):
    s.spot(n, x, 80)
s.spot("KEEPER", 122, 54)
