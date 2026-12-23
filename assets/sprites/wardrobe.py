"""小克's wardrobe: hats, clothes, things on his back. Each is an entity of its own that is worn on the rig of the body frame
(see clawd.py). `at` = (dx, n): centre dx px right of the middle of the head, lowest row n px below its top.

Wizard hat, mail cap, headphones, hard hat, dark glasses, chain, cape, knitted hat and fedora follow drawings of Clawd by others
(NOTICE.md); the rest is new."""
from pixart import Anim, Canvas, HOLD, LOOP
from palette import *  # noqa: F401,F403
from scenes.common import art

WORN = []


def worn(name, pic, dx=0, n=2, tpf=1, mode=HOLD):
    WORN.append(Anim(name, pic, tpf, mode, at=(dx, n)))


# ---- hats --------------------------------------------------------------------------------------------------------------
worn("HAT_WIZARD", art(
    "......AAAA..............",
    ".....ABBBBAA............",
    "....ABBYBBBBAA..........",
    "....ABBBBBBBBBA.........",
    "....BB..BBB6BBBA........",
    "........BBBBBBBB........",
    ".......ABBBBBBBBB.......",
    ".......AB6BBBBYBB.......",
    "......ABBBBBBBBBBB......",
    "......ABBBYBBBBBBB......",
    ".....ABBBBBBBB6BBBB.....",
    ".....NNNNNNNNNNNNNN.....",
    "....NNNNNNNGGNNNNNNN....",
    "....NNNNNNNGGNNNNNNN....",
    ".AAAAAAAAAAAAAAAAAAAAAA.",
    "BBBBBBBBBBBBBBBBBBBBBBBB"))
worn("HAT_CHEF", art(
    "......66666.6666........",
    "....66666666666666......",
    "...6666666666666666.....",
    "...66666666666666665....",
    "...66566666656666665....",
    "....6656666656666655....",
    ".....66566665666655.....",
    ".....55555555555555.....",
    "....6666666666666666....",
    "....6666666666666665....",
    "....5555555555555555...."))
worn("HAT_MAIL", art(
    "......BBBBBBBBBB........",
    "....BBAAAAAAAAAABB......",
    "....BAAAAAYYAAAAABB.....",
    "....BAAAAYYYYAAAAAB.....",
    "....NNNNNNYYNNNNNNN.....",
    "....NNNNNNNNNNNNNNNNN...",
    "...............AAAAAAAA."))
worn("HAT_STRAW", art(
    "...........yyyyyyyyyy...........",
    "..........yssYssYssYss..........",
    "..........sYssYssYssYs..........",
    "..........RRRRRRRRRRRR..........",
    "..........RRrRRRRRrRRR..........",
    "....yyssYssYssYssYssYssYss......",
    "...ssYssYssYssYssYssYssYsstt....",
    ".....ttttttttttttttttttttt......"))
worn("HAT_HARD", [art(
    ".......GGGGGGGGGG.......",
    ".....GGOGGGGGGGOGG......",
    "....GGGOGG%%GGGOGGG.....".replace("%", l),
    "....GGGOG%%%%GGOGGG.....".replace("%", l),
    "....GGGOGG%%GGGOGGG.....".replace("%", l),
    "..OOOOOOOOOOOOOOOOOOOO..",
    ".YYYYYYYYYYYYYYYYYYYYYY.") for l in "O+"])
worn("HAT_FEDORA", art(
    ".......1111..1111.......",
    "......111111111111......",
    ".....11111111111111.....",
    ".....1k111111111111.....",
    ".....1k111111111111.....",
    ".....uuuuuuuuuuuuuu.....",
    ".....bbbbbbbbbbbbbb.....",
    "..kkkkkkkkkkkkkkkkkkkk..",
    ".1111111111111111111111."))
worn("HAT_SPACE", art(
    "...!....................",
    "...4....................",
    "...4..455555555554......",
    "....455..........554....",
    "...45..............54...",
    "..45...66...........54..",
    "..5...6..............5..",
    "..5...6..............5..",
    "..5..................5..",
    "..5..................5..",
    "..5..................5..",
    "..45................54..",
    "...455555555555555554...",
    "....4444444444444444...."), n=9)
worn("HAT_DIVER", art(
    "......................RR",
    "......................66",
    "......................RR",
    "......................RR",
    "....33333333333333333.RR",
    "...3TTTTTTTTTTTTTTTT3.RR",
    "...3T......TT......T3.RR",
    "...3T.6....TT.6....T3RR.",
    "...3TT....TTTT....TTRR..",
    "....3TTTTTT33TTTTTT3....",
    "......33333..33333......"), n=7)
worn("HAT_PIRATE", art(
    "........11111111........",
    "......111111111111......",
    "....1111116666111111....",
    "...111111666666111111...",
    "..1111111616616111111...",
    ".111111111666611111111..",
    ".1111111116116111111111.",
    "GGGGGGGGGGGGGGGGGGGGGGGG",
    ".1111111111111111111111."))
worn("HAT_PHONES", art(
    "......eeeeeeeeeeee......",
    "....eeAAAAAAAAAAAAee....",
    "...eA..............Ae...",
    "...e................e...",
    "..BB................BB..",
    ".NBBB..............BBBN.",
    ".NBAB..............BABN.",
    ".NBAB..............BABN.",
    ".NBBB..............BBBN.",
    "..BB................BB.."), n=6)
worn("HAT_NINJA", art(
    "........2111111111111112",
    "..R.....1111111111111111",
    ".RRR....RRRRRRRRRRRRRRRR",
    "RR.RRRRR................",
    "...RR...................",
    "..RR....................",
    "........................",
    "........1111111111111111",
    "........1111111111111111",
    "........2111111111111112"), dx=-4, n=10)
worn("HAT_BERET", art(
    ".........W..............",
    "....WRRRRRRRRRRR........",
    "..WRRRrRRRRRRRRRRRR.....",
    "..WWRRRRRRRRRRRRRRRR....",
    "....WWWWWWWWWWWWWWWW...."))
worn("HAT_SANTA", art(
    "........RRRRRR..........",
    "......RRrRRRRRRRR.......",
    ".....RRRRRRRRRRRRRR.....",
    ".....RRRRRRRRRRRWRRR....",
    "....RRRRRRRRRRRRRWRRR...",
    "....RRRRRRRRRRRR.WWRR...",
    "...666666666666666.555..",
    "..66666666666666666555..",
    "...555555555555555.555.."))
worn("HAT_KNIT", art(
    "....AaB.................",
    "...AaAaAB...............",
    "...aAaABB...............",
    "...BAaABBBAAAB..........",
    ".....BBBAaAaAAABB.......",
    ".....BBAAaAAaAAABBB.....",
    "....BaaAaaaAaaaAaaBB....",
    "....BaaBaaaBaaaBaaaB....",
    "....BBBBBBBBBBBBBBBB...."))
worn("HAT_CROWN", art(
    "....Y....Y....Y.",
    "...GG...GGG..GG.",
    "...GYG.GYGYG.GYG",
    "...GYYGYYYYYGYYG",
    "...GGRGGGcGGGRGG",
    "...OOOOOOOOOOOOO"), dx=-1, n=1)
worn("HAT_PARTY", art(
    ".......YY.......",
    "......YyyY......",
    ".......TT.......",
    "......rrTT......",
    "......TrrT......",
    ".....yTTrry.....",
    ".....yyTTrr.....",
    "....rryyTTrr....",
    "....rrryyTTr....",
    "...TTrrryyTTr..."), n=1)
worn("HAT_NIGHT", art(
    ".......AAAAAA...........",
    ".....AAaAAAAAAAA........",
    "....AAAAAAyAAAAAAAA.....",
    "....AyAAAAAAAAABBAAAA...",
    "....AAAAAAAAyAAA.BBAAB..",
    "....AAAAyAAAAAAA...AAB..",
    "....pppppppppppp..66....",
    "....ssssssssssss..66...."))
worn("HAT_GRAD", art(
    "...........11...........",
    "........11111111........",
    "....1111112211111111....",
    ".111111111111111111GG11.",
    "....11111111111111.G....",
    ".....111111111111..G....",
    ".....111111111111.YYY..."))
worn("HAT_VIKING", art(
    "..cc........................cc..",
    ".css........................ssc.",
    ".css........................ssc.",
    ".csss......5444444444......sssc.",
    "..csss...54444444444443...ssst..",
    "...csss.5444444GG444443..ssst...",
    "....tttt544444GGGG444433tttt....",
    "........44G444GGGG444G43........",
    "........GGGGGGGGGGGGGGOO........"))
worn("HAT_COWBOY", art(
    "...........www....www...........",
    "..........wwwwwwwwwwwb..........",
    "..........wwwwwwwwwwwb..........",
    "..........wwwwwwwwwwwb..........",
    ".....w....uuuuuuuuuuuu....w.....",
    "....www..wwwwwwwwwwwwwwwwwb.....",
    ".....bwwwwwwwwwwwwwwwwwwbb......",
    ".......bbbbbbbbbbbbbbbb........."))
worn("HAT_FLOWER", art("..rr.rr.", ".rrYrrr.", "..rYYr..", ".rrrrrr.", "..rrMr..", "....M..."), dx=4, n=1)
worn("HAT_SPROUT", art(".LL..L..", "LSSLLSL.", ".SSM.S..", "...MM...", "...M....", "...M...."), n=1)
worn("HAT_HALO", art("....yyyyyyyy....", "..yy........yy..", "..yy........yy..", "....YYYYYYYY....", "................", "................", "................"), n=0)
worn("HAT_HORNS", art(".R............R.", ".RR..........RR.", ".rRR........RRr.", "..RRR......RRR.."), n=1)
worn("HAT_BOX", art(          # a cardboard box; he looks out through the handle hole
    "..ssss............ssss..",
    ".tttsssssssssssssssttts.",
    "..wwwwwwwwwwwwwwwwwwww..",
    "..oooooooooooooooooooo..",
    "..oooo............oooo..",
    "..ooo..............ooo..",
    "..oooo............oooo..",
    "..oooooooooooooooooooo..",
    "..ooooooooRRoooooooooo..",
    "..oooooooRRRRooootttoo..",
    "..ooooooooRRoooootttow..",
    "..woooooooooooooooooow..",
    "..wwwwwwwwwwwwwwwwwwww.."), n=10)
worn("HAT_UFO", art("......444444......".center(24, "."), "....44iiiiii44....".center(24, "."), "..4444444444444444..".center(24, "."), ".333!33+33*33~33!333.".center(24, ".")[:24]), n=0)

# animal hoods: his own colour changes with them (SKIN)
worn("EARS_FROG", art("...LLLL......LLLL.......", "...L66L......L66L.......", "...Lk6L......Lk6L.......", "...LLLL......LLLL......."), dx=1, n=1)
worn("EARS_CAT", art("....3...............3...", "....33.............33...", "....3r3...........3r3...", "....3rr3.........3rr3..."), n=1)
worn("EARS_BUNNY", art("...66......66...", "..6rr6....6rr6..", "..6rr6....6rr6..", "..6rr6....6rr6..", "..6rr6....6rr6..", "..66r6....6r66..", "...666....666..."), n=1)
worn("EARS_BEAR", art("..www......www..", ".wwbww....wwbww.", ".wbbbw....wbbbw.", "..www......www.."), n=1)
worn("EARS_BEE", art("..kk........kk..", "..kk........kk..", "....k......k....", "....k......k....", ".....k....k....."), n=0)
worn("EARS_DINO", art("...........LL...........", "......LL..LSSL..LL......", ".....LSSL.LSSL.LSSL.....", "....LSSSSLSSSSLSSSSL...."), n=1)

# ---- glasses -------------------------------------------------------------------------------------------------------------
worn("GLASSES", art("..WWWWWW..WWWWWW..".center(24, "."), "..W....WWWW....W..".center(24, "."), "..W....W..W....W..".center(24, "."), "..W....W..W....W..".center(24, "."), "...WWWW....WWWW...".center(24, ".")), n=5)
worn("SHADES", art("..kkkkkkkkkkkkkkkkkkkk..", "...kk6k6kkk..kk6k6kkk...", "...kkk6kkkk..kkk6kkkk...", "....kkkkkk....kkkkkk....", ".....kkkk......kkkk....."), n=6)

# ---- clothes, drawn over the body ----------------------------------------------------------------------------------------
worn("SUIT_WIZARD", art("NNNNNNNGGNNNNNNN", "BBBBBBBNNBBBBBBB", "BYBBBBBNNBBBBYBB", "BBBB6BBNNBBBBBBB", "BBBBBBBNNBB6BBBB", "GGGGGGGGGGGGGGGG"), n=12)
worn("SUIT_APRON", art("..6..........6..", "..666666666666..", "..666666666666..", "..665555555566..", "..665666666566..", "..666666666666.."), n=12)
worn("SUIT_SPACE", art("5555555555555555", "6666666666666666", "666666662222!266", "666RR66622222266", "6666666666666666", "5555555555555555"), n=12)
worn("SUIT_CHAIN", art("G..............G", "GY............GG", ".GY..........GG.", "..GYG......GGY..", "....GYGGGYGG....", "......GYYG......", ".....GYGGYG.....", ".....GYGGYG.....", "......GYYG......"), n=15)
worn("SUIT_BEARD", art("..666666666666..", ".66666666666665.", ".66666666666655.", "..665666666555..", "...6666655555...", ".....65555......"), n=13)
worn("SUIT_CAPE", art("RRRRRRRRRRRRRRRR", "WRRRRRRWWRRRRRRW", ".....WRRRRW.....", "......W..W......"), n=9)
worn("SUIT_SCARF", art("..TTTTTTTTTTTTTTTTTTTT..", ".TTiTTiTTiTTiTTiTTiTTiT.", "..eTTeTTeTTeTTeTTeTTeT..", ".................TTiT...", ".................TiTT...", ".................TTiT...", ".................i.i.i.."), n=12)
worn("SUIT_BEE", art("1111111111111111", "1111111111111111", "................", "................", "1111111111111111", "1111111111111111"), n=11)
worn("SUIT_PUMPKIN", art("...O...OO...O...", "...O...OO...O...", "..O....OO....O..", "..O...OYYO...O..", "..OYYO.OO.OYYO..", "...OYYYYYYYYO...", "...O.OYYYYO.O...", "....O..OO..O...."), n=12)
worn("SUIT_TIE", art("......6666......", ".......RR.......", ".......Rr.......", "......RRRR......", "......RrRR......", ".......RR......."), n=13)
worn("SUIT_SHEET", art(      # a bed sheet: tonight he is a ghost
    ".......6666666666.......",
    ".....66666666666666.....",
    "....6666666666666666....",
    "....6666666666666665....",
    "...666666666666666665...",
    "...666666666666666665...",
    "..66666666666666666665..",
    "..66666666666666666665..",
    "..66666666666666666655..",
    ".6666666666666666666655.",
    ".6666666666666666666655.",
    ".6666656666666566666555.",
    ".6666656666666566666555.",
    "666666566666665666665555",
    "6666.6656666.6656666.555",
    ".66...665.66...665.66..."), n=15)
HOLO = [CRAB, OAK, LEAF, FOAM, PALE, LILAC, ROSE]


def _holo():
    """Body of the reference drawing in diagonal bands; the script turns the colours round and round."""
    c = Canvas(24, 16)
    for y in range(16):
        for x in range(24):
            on = 4 <= x < 20 and y < 12 or 4 <= y < 8 or y >= 12 and x in (4, 5, 8, 9, 14, 15, 18, 19)
            if on:
                c.set(x, y, HOLO[(x + 2 * y) // 4 % 7])
    return c


WORN.append(Anim("SUIT_HOLO", _holo(), 1, HOLD, at=(0, 16), fixed=HOLO))

# ---- on his back, drawn before the body ------------------------------------------------------------------------------------
worn("BACK_MAIL", art("..BBBBBBBB......", ".BAAAAAAAAB.....", ".BAAAAYAAAB.....", ".BAAYYYYYAB.....", ".BAAAYYYAAB.....", ".BAAYAAAYAB.....", ".BBBBBBBBBB.....", ".BAAAAAAAAB.....", ".BAAAAAAAAB.....", "..BBBBBBBB......"), dx=-8, n=12)
worn("BACK_CAPE", art(
    "....RRRRRRRRRRRRRRRR....",
    "...RRRRRRRRRRRRRRRRRR...",
    "...RRRRRRRRRRRRRRRRRR...",
    "..RRRRRRRRRRRRRRRRRRRR..",
    "..WRRRRRRRRRRRRRRRRRRW..",
    ".RWRRRRRRRRRRRRRRRRRRWR.",
    ".RWRRRRWRRRRRRRRWRRRRWR.",
    ".RWRRRRWRRRRRRRRWRRRRWR.",
    "RRWRRRRWRRRRRRRRWRRRRWRR",
    "RRWRRRRWRRRRRRRRWRRRRWRR",
    "RR.RRRRW.RRRRRR.WRRRR.RR"), n=16)
worn("BACK_JETS", art("..444444..............444444....", "..455554..............455554....", "..455554..............455554....", "..4!!!!4..............4!!!!4....", "..455554..............455554....", "..444444..............444444....", "...3333................3333.....", "..333333..............333333...."), n=13)
worn("BACK_WINGS", [art("..pp......................pp....", ".pppp....................pppp...", "pppppp..................pppppp..", "ppcpppp................ppppcpp..", ".pcppcpp..............ppcppcp...", "..pcppcpp............ppcppcp....", "...pppcppp..........pppcppp.....", ".....ppppp..........ppppp......."),
                         art("................................", "................................", "..ppp....................ppp....", "ppppppp................ppppppp..", "ppcppppp..............ppppppcpp.", ".ppcppcpp............ppcppcpp...", "...ppcpppp..........ppppcpp.....", ".....ppppp..........ppppp.......")], n=11, tpf=5, mode=LOOP)
worn("BACK_BEE", [art("...ii......................ii...", "..iiii....................iiii..", "..iiiii..................iiiii..", "...iiiii................iiiii...", "....iiiii..............iiiii....", "......iii..............iii......"),
                       art("................................", "................................", "................................", "..iiiiiii..............iiiiiii..", ".iiiiiiiii............iiiiiiiii.", "...iiiiiii............iiiiiii...")], n=9, tpf=2, mode=LOOP)
worn("BACK_TAIL", art("......3.........", ".....33.........", ".....33.........", "......33........", ".......333......", "........3333...."), dx=-8, n=13)

ANIMS = WORN
