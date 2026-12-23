"""Sky, weather and events."""
from pixart import Anim, Canvas, HOLD, LOOP
from palette import *  # noqa: F401,F403
from scenes import common
from scenes.common import art


def _sun():
    c = Canvas(16, 16)
    c.disc(8, 8, 7, GLOW_Y).disc(8, 8, 5, WHITE)
    return c


def _moon():
    c = Canvas(16, 16)
    c.disc(8, 8, 7, STAR).disc(7, 7, 5, WHITE).rect(5, 4, 2, 2, STAR).rect(9, 8, 3, 2, STAR).set(6, 10, STAR).set(10, 5, STAR)
    return c


CLOUDS = [art(
    "...........666666...............",
    ".........6666666666...6666......",
    "....66666666666666666666666.....",
    "..666666666666666666666666666...",
    ".66666666666666666666666666666..",
    "6666666666666666666666666666666.",
    ".55566655666666555566666555666..",
    "....55555555555555555555555....."),
    art(
    "................................",
    "..............66666.............",
    ".......666..6666666666..........",
    ".....6666666666666666666........",
    "...66666666666666666666666......",
    "..6666666666666666666666666.....",
    "...55666655566665555666555......",
    ".....555555555555555555........")]
CLOUDS = [c.recolor({WHITE: PAPER}) for c in CLOUDS]             # white would shine at night
BOAT = art(
    "................................b.......",
    "........................333.....b.......",
    ".......................3+++3....b.......",
    "........................333.....b.......",
    "bbbb..........................bbb.....bb",
    "bRRRbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbRb",
    ".bRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRb.",
    "..bccccccccccccccccccccccccccccccccccb..",
    "...bRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRb...",
    "....bRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRb....",
    ".....bbbbbbbbbbbbbbbbbbbbbbbbbbbbbb.....")
WHALE = art(
    ".................................ii..ii.........",
    "..................................iiii..........",
    "...................................ii...........",
    "...................................ii...........",
    "AA..AA...........BBBBBBBBBBBBBBBBBBBBB..........",
    "AAAAAA.......BBBBBBBBBBBBBBBBBBBBBBBBBBBB.......",
    ".AAAA......BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB.....",
    "...AAA...BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB....",
    "....AAABBBBBBBBBBBBBBBBBBBBBBBBBBBBBkkBBBBBBB...",
    ".....BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBk6BBBBBBB...",
    "......BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB...",
    ".......BBBBBBBBBBBNNBBBBBBBBBBaaaaaaaaaaaaaa....",
    "........BBBBBBBBBNNNNBBBBBaaaaaaaaaaaaaaaaa.....",
    "..........BBBBBBBBNNNBaaaaaaaaaaaaaaaaaaa.......",
    ".............BBBBBBBaaaaaaaaaaaaaaaaa...........")
UFO = art(
    ".........aaaaaa.........",
    ".......aa6aaaaaaa.......",
    "......aa6aaL.Laaaa......".replace("L.L", "LLL"),
    "......aaaaaLkLkaaa......".replace("LkLk", "LkLL"),
    "...444444444444444444...",
    ".4445555555555555555444.",
    "44!44+44*44~44!44+44*444",
    ".3333333333333333333333.",
    "....333333333333333333..")
SNOWMAN = art(
    ".....111111.....",
    ".....111111.....",
    ".....RRRRRR.....",
    "...1111111111...",
    ".....666666.....",
    "....66k66k66....",
    "....666CCCC6....",
    "....66666665....",
    ".....666655.....",
    "....TTTTTTTT....",
    "..w66TTi6665.w..",
    "..ww666Ti6665w..",
    "...66661666665..",
    "..666666666665..",
    "..666661666665..",
    "..666666666655..",
    "...6666666655...")
TREE = art(             # the holiday tree
    "...........Y............",
    "..........YyY...........",
    "...........Y............",
    "..........FFF...........",
    ".........FMMMF..........",
    "........FM!MMMF.........",
    ".......FMMMM+MMF........",
    ".........FMMMF..........",
    ".......FMM*MMMMF........",
    "......FM+MMMMM!MF.......",
    ".....FMMMMM~MMMMMF......",
    ".......FMMMMMMMF........",
    ".....FM~MMMMM+MMMF......",
    "....FMMMM!MMMMMMMMF.....",
    "...FMMMMMMMM*MMM!MMF....",
    "..FM+MMMM~MMMMMMMMMMF...",
    "..........bww...........",
    "..........bww...........",
    "........RRRRRRR.........",
    "........WRRRRRW.........")

FURNITURE = {           # in the order of FURN (game/town/shop.pin); the colours come from sub-palettes that other sprites use already
    "PLANT": {CREAM: SAND, BARK: WOOD}, "POSTER": {CRAB: GOLD, BUTTER: LEMON}, "RUG": {CREAM: PAPER}, "LAMP": {},
    "TANK": {WAT0: BLUE, WAT1: AZURE, ICE: LILAC, BARK: COAL, STEEL: SLATE, SAND: PAPER, OCHRE: GOLD, LEMON: GOLD, GLOW_G: SAGE},
    "RECORD": {DUSK: INK, SLATE: STEEL}, "LIGHTS": {}, "BEAN": {},
}
ANIMS = [
    Anim("SUN", _sun(), 1, HOLD), Anim("MOON", _moon(), 1, HOLD), Anim("CLOUD", CLOUDS, 1, HOLD), Anim("BOAT", BOAT, 1, HOLD), Anim("WHALE", WHALE, 1, HOLD), Anim("UFO", UFO, 1, HOLD),
    Anim("SNOWMAN", SNOWMAN, 1, HOLD), Anim("TREE", TREE, 1, HOLD),
] + [Anim("F_" + n, getattr(common, "F_" + n).recolor(FURNITURE[n]), 1, HOLD) for n in FURNITURE]
