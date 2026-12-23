"""The computer studio: server rack, desk, coffee, arcade cabinet."""
from palette import *  # noqa: F401,F403
from pixart import Scene
from scenes.common import art, doorway, panel, planks, wall

SCENE = s = Scene("STUDIO", 1, 20, 12)
s.bg = {"mode": 0, "a": DUSK}
c = s.back

wall(c, DUSK, top=(OAK, WOOD, BARK))
for x in range(0, 160, 16):
    c.vline(x + 3, 5, 51, NIGHT).vline(x + 11, 5, 51, NIGHT)
    c.set(x + 7, 19, SLATE).set(x + 15, 35, SLATE)
panel(c, BARK, WOOD, UMBER)
planks(c, OAK, WOOD, BARK)

# server rack, x 16..39: the same unit five times
c.rect(16, 14, 24, 64, COAL).vline(16, 14, 64, STEEL).vline(39, 14, 64, INK).hline(16, 14, 24, STEEL).hline(16, 15, 24, SLATE)
for i in range(7):
    y = 18 + i * 8
    c.rect(18, y, 20, 6, SLATE).hline(18, y, 20, STEEL).hline(18, y + 5, 20, INK)
    c.set(20, y + 2, (GLOW_G, GLOW_C)[i % 2]).set(22, y + 2, GLOW_G).set(24, y + 2, (GLOW_Y, GLOW_G)[i % 2])
    for x in range(27, 37, 2):
        c.vline(x, y + 2, 2, INK)
    c.set(20, y + 3, INK)
c.rect(17, 74, 22, 4, COAL).rect(18, 78, 4, 2, INK).rect(34, 78, 4, 2, INK)

# desk, x 48..103
c.rect(46, 58, 60, 3, OAK).hline(46, 58, 60, TAN).hline(46, 61, 60, BARK)
c.rect(48, 62, 16, 18, WOOD).vline(48, 62, 18, OAK).rect(50, 64, 12, 6, OAK).rect(50, 72, 12, 6, OAK).rect(55, 66, 3, 1, UMBER).rect(55, 74, 3, 1, UMBER)
c.rect(100, 62, 3, 18, WOOD).vline(100, 62, 18, OAK).rect(64, 62, 36, 3, UMBER)


def monitor(x, y, w, h, lines):
    c.rect(x, y, w, h, COAL).hline(x, y, w, STEEL).vline(x, y, h, STEEL).rect(x + 2, y + 2, w - 4, h - 4, INK)
    for j, (dx, n, col) in enumerate(lines):
        c.hline(x + 3 + dx, y + 4 + 2 * j, n, col)
    c.rect(x + w // 2 - 2, y + h, 4, 3, SLATE).hline(x + w // 2 - 4, y + h + 3, 8, STEEL)


monitor(48, 32, 24, 22, ((0, 6, GLOW_C), (2, 9, GLOW_G), (2, 5, STEEL), (4, 10, GLOW_G), (4, 6, GLOW_Y), (2, 3, GLOW_C), (0, 8, GLOW_G)))
monitor(74, 32, 24, 22, ((0, 4, GLOW_Y), (0, 0, INK), (3, 2, GLOW_R), (3, 12, GLOW_R), (0, 0, INK), (0, 10, STEEL), (0, 5, GLOW_G)))
c.rect(60, 56, 22, 2, STEEL).hline(60, 56, 22, SILVER)
c.paste(art("44.", "555", "5C5", "555"), 98, 54)
c.paste(art("..L.L", ".LSL.", "L.SLS", "..M..", ".ccc.", ".css."), 40, 52)

# notes and a poster
c.rect(52, 12, 7, 8, BUTTER).hline(53, 14, 5, OCHRE).hline(53, 16, 4, OCHRE).rect(61, 14, 7, 8, BLUSH).hline(62, 16, 5, RED).hline(62, 18, 3, RED).rect(70, 11, 7, 8, MINT).hline(71, 13, 5, SAGE).hline(71, 15, 4, SAGE)
c.rect(84, 8, 16, 20, PAPER).rect(85, 9, 14, 18, CRAB).rect(88, 13, 8, 6, CREAM).set(89, 15, INK).set(94, 15, INK).hline(87, 22, 10, PAPER).hline(87, 24, 7, PAPER)

# coffee corner, x 106..119
c.rect(106, 58, 14, 22, WOOD).hline(106, 58, 14, TAN).hline(106, 59, 14, OAK).vline(106, 60, 20, OAK).rect(108, 62, 10, 7, OAK).rect(108, 71, 10, 7, OAK).set(113, 65, UMBER).set(113, 74, UMBER)
c.rect(107, 40, 12, 18, RED).hline(107, 40, 12, ROSE).vline(107, 40, 18, ROSE).rect(109, 42, 8, 3, COAL).set(110, 43, GLOW_G).set(112, 43, GLOW_Y).rect(109, 47, 8, 9, INK).rect(111, 47, 4, 2, SILVER).rect(111, 52, 4, 4, WHITE).set(115, 53, WHITE).hline(109, 56, 8, STEEL)

# arcade cabinet, x 122..143
c.poly([(122, 26), (142, 26), (142, 79), (122, 79)], NAVY).vline(122, 26, 54, BLUE).vline(143, 26, 54, INK).hline(122, 25, 21, BLUE)
c.rect(124, 27, 18, 6, CRAB).hline(124, 27, 18, CRAB_L).set(127, 30, INK).set(130, 30, INK).rect(133, 29, 6, 2, BUTTER)
c.rect(124, 35, 18, 15, INK).rect(125, 36, 16, 13, DEEP).hline(125, 46, 16, OCHRE).rect(128, 42, 3, 3, CRAB).rect(136, 43, 2, 3, SAGE).set(134, 39, WHITE).set(127, 38, WHITE).set(139, 41, GLOW_Y)
c.rect(121, 52, 23, 5, SLATE).hline(121, 52, 23, STEEL).vline(126, 49, 4, STEEL).rect(125, 48, 3, 2, GLOW_R).rect(131, 53, 2, 2, GLOW_Y).rect(134, 53, 2, 2, GLOW_G).rect(137, 53, 2, 2, GLOW_C)
c.rect(128, 61, 10, 8, COAL).rect(130, 63, 2, 3, GLOW_R).rect(134, 63, 2, 3, GLOW_R).rect(125, 72, 16, 1, BLUE)

# cushion for the cat, x 144..151
c.rect(145, 76, 7, 4, ROSE).hline(145, 76, 7, BLUSH).hline(145, 79, 7, WINE)
doorway(c, 0, WOOD, OAK, UMBER)
doorway(c, 1, WOOD, OAK, UMBER)

s.solid_rect(0, 10, 20, 2)
for n, x in (("DESK", 74), ("RACK", 28), ("COFFEE", 112), ("CABINET", 132), ("DOOR_L", 6), ("DOOR_R", 154)):
    s.spot(n, x, 80)
s.spot("CUSHION", 28, 14)
