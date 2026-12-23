"""小克's room: bed, books, a window with the real sky."""
from palette import *  # noqa: F401,F403
from pixart import Scene
from scenes.common import art, books, doorway, panel, planks, wall

SCENE = s = Scene("ROOM", 0, 20, 12)
s.bg = {"mode": 1, "a": 47, "b": 60, "c": 0}
c = s.back

wall(c, MOSS, top=(OAK, WOOD, BARK))
for x in range(0, 160, 16):
    c.vline(x, 5, 51, FOREST)
    for y in range(8, 56, 16):
        c.set(x + 7, y + 4, SAGE).set(x + 8, y + 3, SAGE).set(x + 9, y + 4, SAGE).set(x + 8, y + 5, FOREST)
panel(c, WOOD, OAK, BARK)
planks(c, TAN, OAK, WOOD)

# window with curtains, x 80..127
c.rect(88, 14, 32, 32, None).rect(88, 13, 32, 3, SAND).hline(88, 13, 32, CREAM).hline(88, 16, 32, OAK)
c.rect(88, 13, 3, 35, SAND).rect(117, 13, 3, 35, SAND).rect(103, 16, 2, 28, SAND).rect(91, 28, 26, 2, SAND).vline(91, 17, 27, OAK).vline(105, 17, 27, OAK)
c.rect(86, 44, 36, 4, CREAM).hline(86, 47, 36, OAK)
for x, a in ((80, 1), (120, -1)):
    c.rect(x, 10, 8, 38, ROSE).vline(x + 3 - a, 10, 38, BLUSH).vline(x + 4 + a, 10, 38, RED).hline(x, 47, 8, RED).hline(x, 36, 8, GOLD)
c.rect(77, 8, 54, 2, BARK).hline(77, 8, 54, OAK).rect(76, 7, 2, 4, GOLD).rect(130, 7, 2, 4, GOLD)
c.paste(art("..L.L...", ".LSLSL..", "..SMS.L.", "...M.LS.", ".CCCCCC.", "..CCCW..", "..CCCW..", "...CC..."), 104, 37)

# bookshelf, x 56..79
c.rect(56, 14, 24, 66, BARK).rect(58, 16, 20, 62, UMBER).vline(56, 14, 66, OAK).hline(56, 14, 24, OAK)
PAGES = (CRAB_M, RED, OCHRE, TEAL, SEA, SAGE, CREAM, PLUM, AZURE, WINE)
for y in (27, 39, 51, 63, 75):
    c.rect(57, y, 22, 2, WOOD).hline(57, y, 22, OAK)
books(c, 58, 17, 13, 9, 3, PAGES)
books(c, 58, 30, 20, 9, 8, PAGES)
books(c, 66, 42, 12, 9, 5, PAGES)
books(c, 58, 54, 14, 9, 11, PAGES)
books(c, 58, 66, 20, 9, 21, PAGES)
c.disc(61, 46, 3, SEA).set(60, 45, SAGE).set(61, 46, SAGE).set(62, 44, FOAM).hline(59, 50, 5, GOLD).vline(61, 49, 2, GOLD)     # globe
c.paste(art("..LL.", ".LSSL", "..SM.", ".rrr.", ".rRr."), 72, 22)
c.paste(art(".YY..", "YccY.", "YckY.", ".YY..", ".OO.."), 73, 58)                                                                    # clock

# bed with a patchwork quilt, x 16..55
c.rect(16, 44, 3, 36, BARK).vline(16, 44, 36, OAK).rect(15, 42, 5, 3, WOOD).hline(15, 42, 5, OAK).rect(19, 50, 2, 14, WOOD)
c.rect(20, 62, 32, 12, CREAM).rect(20, 72, 32, 4, SAND)
c.rect(20, 57, 12, 6, PAPER).hline(21, 56, 10, PAPER).hline(20, 62, 12, SAND).vline(31, 58, 4, SAND)
QUILT = (CRAB, BUTTER, TEAL, CREAM, ROSE, SAGE)
for i in range(4):
    for j in range(3):
        c.rect(32 + i * 5, 58 + j * 5, 5, 5, QUILT[(i * 2 + j * 3) % 6])
        c.set(34 + i * 5, 60 + j * 5, PAPER if (i + j) % 2 else OCHRE)
c.hline(32, 57, 20, PAPER)
c.rect(52, 60, 3, 20, BARK).vline(52, 60, 20, OAK).rect(51, 58, 5, 3, WOOD).hline(51, 58, 5, OAK).rect(19, 76, 33, 2, UMBER)

# pictures over the bed
c.rect(24, 16, 24, 16, OAK).rect(25, 17, 22, 14, NAVY).hline(24, 16, 24, SAND)
c.set(28, 20, BUTTER).set(41, 19, PALE).set(34, 18, PAPER).rect(25, 27, 22, 4, BLUE).hline(25, 27, 22, AZURE)
c.rect(31, 23, 9, 4, PALE).rect(30, 24, 11, 3, PALE).set(32, 25, INK).set(41, 23, PALE).set(42, 22, PALE).hline(31, 26, 7, FOG)      # whale

# table with a lava lamp, floor lamp
c.rect(130, 58, 14, 2, OAK).hline(130, 58, 14, SAND).rect(132, 60, 2, 20, WOOD).rect(140, 60, 2, 20, WOOD).hline(134, 68, 6, BARK)
c.paste(art("..44..", ".R!!R.", ".!~~!.", ".+!~+.", ".+++*.", "..**..", ".4444.", "443344"), 134, 50)
c.rect(147, 36, 2, 42, BARK).vline(148, 36, 42, OAK).rect(144, 77, 8, 2, BARK).hline(144, 77, 8, WOOD)
c.poly([(145, 26), (150, 26), (152, 36), (143, 36)], BUTTER).hline(144, 36, 8, GOLD).hline(145, 26, 6, PAPER)

doorway(c, 0, WOOD, OAK, UMBER)
doorway(c, 1, WOOD, OAK, UMBER)

# rug: two ends and a middle that repeats
for x in range(56, 112):
    d = 0 if 60 <= x < 108 else 2
    for y, col in ((83, WINE), (84, ROSE), (85, CREAM), (86, CREAM if x % 8 in (3, 4) else CRAB), (87, BUTTER if x % 8 in (2, 3, 4, 5) else CRAB), (88, BUTTER if x % 8 in (2, 3, 4, 5) else CRAB), (89, CREAM if x % 8 in (3, 4) else CRAB), (90, CREAM), (91, ROSE), (92, WINE)):
        if 83 + d <= y <= 92 - d:
            c.set(x, y, WINE if x in (56, 111) or d and y in (85, 90) else col)
for y in range(84, 92, 2):
    c.set(54, y, SAND).set(55, y, CREAM).set(112, y, CREAM).set(113, y, SAND)

s.keep = {(16, 0), (9, 0), (17, 4), (19, 4), (13, 1)}
s.solid_rect(0, 10, 20, 2)
for n, x in (("BED", 36), ("SHELF", 67), ("WINDOW", 104), ("LAMP", 147), ("PLANT", 107), ("DESKTOY", 137), ("DOOR_L", 6), ("DOOR_R", 154), ("FLOOR", 84)):
    s.spot(n, x, 80)
