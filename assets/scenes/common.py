"""Tiles that several places or the scripts use: water, ladder, crops, bushes, ores, furniture; and brushes for scenes."""
from pixart import Canvas, TileSet
from palette import *  # noqa: F401,F403

KEY = {".": None, "k": INK, "n": NIGHT, "d": DUSK, "u": UMBER, "b": BARK, "w": WOOD, "o": OAK, "t": TAN, "s": SAND, "c": CREAM, "p": PAPER,
       "C": CRAB, "R": RED, "r": ROSE, "h": BLUSH, "W": WINE, "O": OCHRE, "G": GOLD, "Y": LEMON, "y": BUTTER,
       "P": PINE, "F": FOREST, "M": MOSS, "S": SAGE, "L": LEAF, "m": MINT, "D": DEEP, "e": SEA, "T": TEAL, "f": FOAM, "i": ICE,
       "N": NAVY, "B": BLUE, "A": AZURE, "a": PALE, "l": PLUM, "g": GRAPE, "v": LILAC, "1": COAL, "2": SLATE, "3": STEEL, "4": SILVER, "5": FOG, "6": WHITE,
       "0": WAT0, "7": WAT1, "8": WAT2, "9": WAT3, "!": GLOW_R, "+": GLOW_Y, "*": GLOW_G, "~": GLOW_C}


def art(*rows):
    return Canvas.ascii(rows, KEY)


def row(*pics, h=None):
    """pictures side by side"""
    h = h or max(p.h for p in pics)
    c, x = Canvas(sum(p.w for p in pics), h), 0
    for p in pics:
        c.paste(p, x, h - p.h)
        x += p.w
    return c


# ---- brushes for rooms. Rows of tiles: 0 moulding, 1-6 wall, 7-8 wainscot, 9-11 floor. People stand on y = 80.
def planks(c, light, mid, dark, y=72, step=32):
    """wooden floor in perspective; repeats every `step` pixels"""
    c.rect(0, y, c.w, c.h - y, mid)
    edges = [0, 4, 10, 18, 30]
    for i, e in enumerate(edges[:-1]):
        if y + e >= c.h:
            break
        c.hline(0, y + e, c.w, dark if i else light)
        if i:
            c.hline(0, y + e + 1, c.w, light)
        for jx in range((i * 24 + 4) % step, c.w, step):
            for yy in range(e + 1, min(c.h - y, edges[i + 1])):
                c.set(jx, y + yy, dark)
            if i:
                c.hline(jx + 13, y + min(c.h - y - 1, e + 4), 6, dark if i % 2 else light)
    return c


def checker(c, a, b, line, y=72):
    """tiled floor in perspective, repeats every 32 pixels"""
    for i, (yy, h) in enumerate(((0, 4), (4, 6), (10, 8), (18, 6))):
        for x in range(-16, c.w, 16):
            c.rect(x + (i % 2) * 8, y + yy, 16, h, a if (x // 16 + i // 2) % 2 else b)
        c.hline(0, y + yy, c.w, line)
    return c


def wall(c, colour, y0=8, y1=56, top=(None, None, None)):
    """plain wall with a moulding (light, mid, dark) at the ceiling"""
    c.rect(0, y0, c.w, y1 - y0, colour)
    a, b, d = top
    c.rect(0, 0, c.w, 8, colour).rect(0, 0, c.w, 4, b).hline(0, 0, c.w, d).hline(0, 3, c.w, a).hline(0, 4, c.w, d)
    return c


def panel(c, face, light, dark, y=56, h=16, step=16):
    """wainscot"""
    c.rect(0, y, c.w, h, face).hline(0, y, c.w, light).hline(0, y + 1, c.w, light).hline(0, y + 2, c.w, dark)
    for px in range(0, c.w, step):
        c.vline(px, y + 3, h - 6, dark).vline(px + 1, y + 4, h - 8, light)
    return c.hline(0, y + h - 3, c.w, light).rect(0, y + h - 2, c.w, 2, dark)


def doorway(c, side, frame, light, dark, y=40):
    """opening at the edge of a room, one tile wide; side 0 left, 1 right"""
    x = 0 if side == 0 else c.w - 8
    c.rect(x, y, 8, 40, frame).rect(x if side == 0 else x + 2, y + 3, 6, 37, dark).hline(x, y, 8, light)
    c.vline(x + 7 if side == 0 else x, y, 40, light)
    return c


def window(c, x, y, w, h, frame, light, dark, bars=1):
    """panes stay transparent: the sky behind is real"""
    c.rect(x - 3, y - 3, w + 6, h + 6, frame).hline(x - 3, y - 3, w + 6, light).vline(x - 3, y - 3, h + 6, light)
    c.hline(x - 1, y - 1, w + 2, dark).vline(x - 1, y - 1, h + 2, dark)
    c.rect(x, y, w, h, None)
    for i in range(1, bars + 1):
        c.rect(x + i * w // (bars + 1) - 1, y, 2, h, frame)
    c.rect(x, y + h // 2 - 1, w, 2, frame)
    c.rect(x - 5, y + h + 2, w + 10, 3, light).hline(x - 5, y + h + 4, w + 10, dark)
    return c


def books(c, x, y, w, h, seed, colours):
    """a row of book spines standing on y + h"""
    import random
    r, px = random.Random(seed), x
    while px < x + w - 1:
        n = r.choice([2, 2, 3])
        n = min(n, x + w - px)
        hh, col = r.randrange(h - 3, h + 1), r.choice(colours)
        c.rect(px, y + h - hh, n, hh, col)
        if n > 2:
            c.set(px + 1, y + h - hh + 2, CREAM)
        px += n
    return c


# ---- water: the engine knows it by these tile numbers. Row 0 surface, row 1 below
def _water():
    c = Canvas(32, 16, WAT0)
    for x in range(32):
        top = (0, 0, 1, 1, 1, 0, 0, 0)[x % 8]
        for y in range(top):
            c.set(x, y, None)
        c.set(x, top, WAT3)
        c.set(x, top + 1, WAT2)
    for x, y, n, k in ((2, 4, 5, WAT1), (11, 3, 4, WAT2), (14, 5, 7, WAT1), (24, 4, 5, WAT2), (28, 6, 4, WAT1), (6, 6, 4, WAT1),
                       (1, 9, 4, WAT1), (12, 11, 6, WAT1), (22, 13, 5, WAT1), (27, 10, 3, WAT1), (6, 14, 4, WAT1)):
        c.hline(x, y, n, k)
    return c


WATER = _water()
LADDER = art("bw....wb", "bwoooowb", "bwwwwwwb", "bw....wb", "bw....wb", "bwoooowb", "bwwwwwwb", "bw....wb")

# ---- crops, 16 x 16 each: seeded, sprout, then young and ripe carrot, wheat, pumpkin, berries
SEEDED = art("................", "................", "................", "................", "................", "................", "................", "................",
             "................", "................", "................", "................", "................", "...t....t...t...", "..btb..bbt.bbb..", ".bbbbbbbbbbbbbb.")
SPROUT = art("................", "................", "................", "................", "................", "................", "................", "................",
             "................", "...L......L.....", "..LSL....LSL.L..", "...S......S..SL.", "...S..L...S..S..", "...SbLSb..S.bS..", "..bbbbSbbbbbbbb.", ".bbbbbbbbbbbbbb.")
CARROT1 = art("................", "................", "................", "................", "................", "................", "................", "..L......L......",
              ".LSL.L..LSL..L..", "..SLLS...SL.LSL.", ".LSS.S.L.SSL.SL.", "..MS.SLS.MS.LS..", "..MSSMS..MSSSM..", "..bMMMb..bMMMbb.", ".bbbbbbbbbbbbbb.", ".bbbbbbbbbbbbbb.")
CARROT2 = art("................", "................", "................", "...L.......L....", "..LSL.L...LSL..L", ".L.SLLS.L..SL.LS", "LSLSS.SLS.LSS.SL", ".SMS.LSMS.SMSLS.",
              "..MSLMSM...MSMS.", "..SMMMS...SMMMS.", "...MMM.....MMM..", "...GCC.....GCC..", "...GCC.....CCC..", "..bCCCb...bCCCb.", ".bbbbbbbbbbbbbb.", ".bbbbbbbbbbbbbb.")
WHEAT1 = art("................", "................", "................", "................", "................", "...L......L.....", "...L..L...L..L..", ".L.S..L.L.S..L.L",
             ".L.S.LS.L.S.LS.L", ".SLS.SS.SLS.SSLS", "..SSLS...SSLSSS.", "..MSSS...MSSSM..", "..MSM....MSSM...", "..MSMb..bMSMb.b.", ".bbbbbbbbbbbbbb.", ".bbbbbbbbbbbbbb.")
WHEAT2 = art("...Y.....Y....Y.", "..YGY...YGY..YGY", "..GYG.Y.GYG..GYG", ".Y.GYYGY.GY.Y.GY", "YGY.GGYG.G.YGYG.", "GYG.G.GY.GYGYGG.", ".GY.G.GG.GG.GYG.", ".GG.O..G.O..G.O.",
             "..G.O..O.O..O.O.", "..O.O.O..O.O..O.", "..O.OO...OO..O..", "...OO.O..OO.O...", "..SO.SO..SOSO.S.", "..bSOSb..bSOSbb.", ".bbbbbbbbbbbbbb.", ".bbbbbbbbbbbbbb.")
PUMPK1 = art("................", "................", "................", "................", "................", "................", "................", "....LL....LL....",
             "...LSSL..LSSLL..", "..LSSSSLLSSSSSL.", "...SMMS.LSSMMS..", "..L.MM.Y..SMM.L.", ".LSLMS.GY..SMLSL", "..MSbSMG.MSbbMS.", ".bbbbbbbbbbbbbb.", ".bbbbbbbbbbbbbb.")
PUMPK2 = art("................", "................", "................", "................", "...LL......LL...", "..LSSL.MM.LSSL..", ".LSSSS.M.LSSSSL.", "..SMMCCMCCSMMS..",
             "....COCGCCOC....", "...CCOCGGCOCC...", "...COCCCGCCOC...", "...COCCCCCCOC...", "...COCCCCCCOC...", "..bOCOCCCCOCOb..", ".bbbOOOOOOOObbb.", ".bbbbbbbbbbbbbb.")
BERRY1 = art("................", "................", "................", "................", "................", "................", "....LL...L......", "...LSSLLLSLL....",
             "..LSSMSSSSSSL...", "..SSMMSSMMSSS...", ".LSMSSSMSSSMSL..", "..SSSMMSSMMSS...", "...MSSMMMSSM....", "..bbMMbbMMbbbb..", ".bbbbbbbbbbbbbb.", ".bbbbbbbbbbbbbb.")
BERRY2 = art("................", "................", "................", "................", "....LLL..LL.....", "..LLSSSLLSSLL...", ".LSSRrSSSSRrSL..", ".SSMRRSMMSRRSSL.",
             "LSRrSSSSSRrSSSS.", "SSRRSMMSSRRSMSSL", ".SSSSRrSMSSSRrS.", ".MSMSRRSSSMSRRM.", "..MSSSMMMSSSMM..", "..bbMMbbMMbMbb..", ".bbbbbbbbbbbbbb.", ".bbbbbbbbbbbbbb.")
CROP = row(SEEDED, SPROUT, CARROT1, CARROT2, WHEAT1, WHEAT2, PUMPK1, PUMPK2, BERRY1, BERRY2)

# ---- things to gather, 16 x 16: berry bush empty and full; mushrooms 8 x 8: brown, red, blue (glows)
BUSH0 = art("................", "................", "................", "......SSS.......", "...SSSLLSSSS....", "..SLLSSSSLLSS...", ".SLSSMSSSSSSSS..", ".SSSMMSSLLSMSSS.",
            "SSLLSSSLSSSSMSSS", "SMSSSSMMSSLLSSMS", ".MMSSSMSSLSSSMM.", ".MFMMSSSMMSSMFM.", "..FMMMMSSMMMFF..", "..FFFMMMMMFFFF..", "...FFFFFFFFFF...", "....b..bb..b....")
BUSH1 = BUSH0.copy()
for _x, _y in ((4, 6), (9, 5), (12, 8), (3, 9), (7, 9), (10, 11), (6, 12), (13, 11)):
    BUSH1.rect(_x, _y, 2, 2, RED).set(_x, _y, ROSE)
BUSH = row(BUSH0, BUSH1)
SHROOM = row(art("........", "...tt...", "..toot..", ".toooot.", ".bbssbb.", "...ss...", "...ss...", "..sssb.."), art("........", "..RRR...", ".RcRRR..", ".RRRcRR.", "RRcRRRW.", "..cs....", "..cs....", ".ccss..."),
             art("...~....", "..~~~...", ".~T~T~..", ".TTTTT..", "...i..~.", "...i.~~~", "..ii..i.", "..ii..i."))

# ---- rocks and ores of the mine, 8 x 8
ROCK = row(art("wwbwwwwb", "wbbbwwbb", "bbwbbbbw", "wbbbbwbb", "bbuwbbbb", "bwbbbubw", "ubbwbbbb", "bubbbbwu"), art("bbwwbbbb", "bwbbbbwb", "bbbubbbb", "wbbbbbbw", "bbwbubbb", "bbbbbwwb", "bubbbbbb", "bbbwbbub"),
           art("44334443", "43333433", "33233332", "34333223", "33322333", "23334333", "33323332", "32233322"), art("33343322", "32333333", "33322343", "22333333", "33433322", "33333233", "32233334", "33332233"))


def _ore(rock, spots, light, mid, dark):
    c = rock.copy()
    for x, y in spots:
        c.rect(x, y, 2, 2, mid).set(x, y, light).set(x + 1, y + 1, dark)
    return c


# copper, silicon, quartz, gold, crystal, ruby
_R1, _R2 = ROCK.crop(0, 0, 8, 8), ROCK.crop(16, 0, 8, 8)
ORE = row(_ore(_R1, ((1, 1), (5, 2), (2, 5), (5, 6)), OAK, CRAB_M, UMBER), _ore(_R1, ((1, 2), (4, 0), (6, 4), (2, 5)), PALE, AZURE, UMBER),
          _ore(_R2, ((1, 1), (5, 1), (3, 4), (6, 5)), WHITE, WHITE, SLATE), _ore(_R2, ((2, 1), (5, 3), (1, 5), (5, 6)), LEMON, GOLD, SLATE),
          _ore(_R2, ((1, 1), (4, 3), (6, 0), (2, 5), (5, 6)), WHITE, GLOW_C, SLATE), _ore(_R1, ((1, 1), (5, 1), (3, 3), (1, 5), (5, 5)), GLOW_R, GLOW_R, UMBER))
LAVA = art("!+!!+!!!", "+!!!!+!+", "!!R!!!!!", "R!!!R!!R", "!!R!!!R!", "R!!R!!!!", "!R!!!R!R", "RRR!RRR!")
CRYSTAL = art("......i.", "..i..ivi", ".ivi.ivg", ".ivg.ivg", "iivgiivg", "ivggivgg", "ivggvvgg", "bbbbbbbb")
BEAM = row(art("oooooooo", "wwwwbwww", "wbwwwwww", "uuuuuuuu", "........", "........", "........", "........"), art(".owwwb..", ".owwwb..", ".owbwb..", ".owwwb..", ".owwwb..", ".owwwb..", ".owwbb..", ".owwwb.."))

# ---- furniture that can be bought and put up; bottom row stands on the floor
F_PLANT = art(".......LL.......", "...LL.LSS.LL....", "..LSSLLS.LSSL...", "..S.SSSSLSS.S...", ".LL..SMSSS.LLL..", "LSSSLSMMSSLSSSL.", "S..SSSMMSSSS..S.", "....SMMMMS......",
              ".....SMMS.......", "......MM........", "...cccccccc.....", "...sttttttb.....", "....sttttb......", "....stttbb......", "....sttttb......", ".....bbbb.......")
F_POSTER = art("pppppppppppppppp", "pNNNNNNNNNNNNNNp", "pNNyNNNNNNNaNNNp", "pNNNNNNYYYNNNNNp", "pNaNNNYYYYYNNyNp", "pNNNNNYYYYYNNNNp", "pNNNNNNYYYNNNNNp", "pNNNNNNNNNNNNaNp",
               "pBBNNNNNNNNNBBBp", "pBBBBNNNBBBBBBBp", "pBBCCCCCCBBBBBBp", "pBBCkCCkCBBBBBBp", "pBCCCCCCCCBBBBBp", "pBBCBCCBCBBBBBBp", "pAAAAAAAAAAAAAAp", "pppppppppppppppp")
F_RUG = art("........................", "...WWWWWWWWWWWWWWWWWW...", ".WWrrrrrrrrrrrrrrrrrrWW.", "WWrrcrrcrrcrrcrrcrrcrrWW", "WrrcccccccccccccccccrrrW", ".WWrrcrrcrrcrrcrrcrrrWW.", "...WWWWWWWWWWWWWWWWWW...", "....s.s.s.s.s.s.s.s.....")
F_LAMP = art("..yyyy..", ".yyyyyy.", ".YYYYYY.", "YYYYYYYY", "YGGGGGGY", "...bb...", "...ww...", "...wb...", "...wb...", "...wb...", "...wb...", "...wb...", "...wb...", "...wb...", "..wwbb..", ".wwbbbb.")
F_TANK = art("3333333333333333", "4i............i4", "4i77777777777774", "40000Y0000000004", "4000YYk000*00004", "40000Y0000*S0004", "4000000000S*0004", "40S0000C00*S0004",
             "4*0S00CCk0S*0004", "4S*0000C000*S004", "4*S0S00000*S0004", "4ssOssssOsssssO4", "3333333333333333", ".b............b.", ".b............b.", ".b............b.")
F_RECORD = art("................", "................", "........4.......", ".......44.......", "......4.........", "..kkkkkk4kk.....", ".kk2kkRkkk2kk...", "wwwwwwwwwwwwwwww",
               "woooooooooooooob", "wokOkOkOkoYoYoob", "wokOkOkOkooooood", "woooooooooooooob", "bbbbbbbbbbbbbbbb", ".b............b.", ".b............b.", ".b............b.")
F_LIGHTS = art("bb....................bb", "..bb......bb......bbbb..", "..!.bbbbbb.+bbbbbb..!...", ".!!!..~....+++..*..!!!..", "..!..~~~....+..***..!...", "......~.........*.......", "........................", "........................")
F_BEAN = art("................", "................", "................", "................", "................", "......AAA.......", "....AAaaAAA.....", "...AaaaAAAAA....",
             "..AAaAAAAAABA...", "..AAAAAAAABBB...", ".AAAAAAAAABBBB..", ".AAAAAAAABBBBB..", "AAAAAAABBBBBBBB.", "AAABBBBBBBBBNBB.", ".BBBBBBBBNNNNB..", "..NNNNNNNNNNN...")

TILES = [TileSet("WATER", WATER), TileSet("LADDER", LADDER), TileSet("CROP", CROP), TileSet("BUSH", BUSH), TileSet("SHROOM", SHROOM), TileSet("ROCK", ROCK), TileSet("ORE", ORE), TileSet("LAVA", LAVA),
         TileSet("CRYSTAL", CRYSTAL), TileSet("BEAM", BEAM), TileSet("F_PLANT", F_PLANT), TileSet("F_POSTER", F_POSTER), TileSet("F_RUG", F_RUG), TileSet("F_LAMP", F_LAMP), TileSet("F_TANK", F_TANK),
         TileSet("F_RECORD", F_RECORD), TileSet("F_LIGHTS", F_LIGHTS), TileSet("F_BEAN", F_BEAN)]
