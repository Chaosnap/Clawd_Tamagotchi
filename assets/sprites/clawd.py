"""小克, the Claude crab: bodies, arms, eyes, mouths.

Standing with open eyes and his arms out he is exactly the reference drawing given for this project (a grid of 12 x 8 squares) at
double size; that must not be changed, and every other picture is built from the same body.
Poses, expressions and costumes are adapted, with the artist's permission, from the Clawd animations of
"Clawd on Desk" by 鹿鹿 (@rullerzhou-afk), https://github.com/rullerzhou-afk/clawd-on-desk. See NOTICE.md.

He is a paper doll. Body, clothes, eyes, arms, hat and tools are entities of their own, so every body can wear every expression and
every costume. The arms are plain rectangles (RECT entities): they need no graphics memory and glide from pose to pose.
The *rig* of a body frame says where the rest belongs:
  face = (dx, n)  eyes: dx px right of the middle, lowest row n px above the feet line
  head = (dx, n)  middle and top of the head; clothes and arms are placed from there
The hardware tilts, sways, stretches and squashes sprites while it draws them (`pose`), so the frames here only contain what
changes shape: legs and outline."""
from pixart import Anim, Canvas, HOLD, LOOP, PINGPONG
from palette import (AZURE, BLUSH, CRAB, CRAB_D, CRAB_L, CRAB_M, FOG, GLOW_C, GOLD, INK, LEMON, OCHRE, PALE, PAPER, RED, ROSE, WHITE, WINE)

REFERENCE = ["..########..", "..#E####E#..", "############", "############", "..########..", "..########..", "..#.#..#.#..", "..#.#..#.#.."]
SKIN = (CRAB, CRAB_M, CRAB_D)   # pixel values 1, 2, 3 of a sub-palette of his own: magic recolours him
LEGS = (0, 4, 10, 14)           # left edges of the four legs, from the left edge of the body


def body(c, x, y, h=12, legs=(4, 4, 4, 4), slant=(0, 0, 0, 0)):
    """The block and four legs. slant: the lower half of a leg is shifted sideways."""
    c.rect(x, y, 16, h, CRAB)
    for lx, n, sl in zip(LEGS, legs, slant):
        up = n // 2
        c.rect(x + lx, y + h, 2, up, CRAB).rect(x + lx + sl, y + h + up, 2, n - up, CRAB)
    return c


def crab(h=16, y=0, legs=(4, 4, 4, 4), dx=0, dy=0, slant=(0, 0, 0, 0), bh=12, turn=False, w=16):
    """dx, dy: where he looks. turn: seen half from the side, his left flank in the shade"""
    c = Canvas(w, h)
    x = (w - 16) // 2
    body(c, x, y, bh, legs, slant)
    if turn:
        c.rect(x, y, 2, bh, CRAB_M)
    c.rig = {"face": (dx, h - y - 6 - dy), "head": (0, h - y)}
    return c


# --- bodies ---------------------------------------------------------------------------------------------------------------
STAND = crab()
# crab walk: he moves sideways, eyes ahead, legs slanted in pairs; played there and back
WALK = [crab(dx=2, legs=(4, 3, 4, 3), slant=(0, 1, -1, 0), turn=True), crab(y=1, dx=2, legs=(3, 3, 3, 3), turn=True), crab(dx=2, legs=(3, 4, 3, 4), slant=(1, -1, 1, -1), turn=True)]
JUMP = [crab(17, 0, legs=(3, 5, 5, 3), dy=-1), crab(17, 1, legs=(3, 4, 4, 3), slant=(0, 0, 0, 0))]


def _duck(step):
    c = Canvas(24, 9)
    c.rect(3, 0, 18, 7, CRAB)
    for i, lx in enumerate((4, 8, 14, 18)):
        c.rect(lx, 7, 2, 2 if (i + step) % 2 else 1, CRAB)
    c.rig = {"face": (0, 4), "head": (0, 9)}
    return c


def _flat():
    """Flat on his face, the legs stick out behind him."""
    c = Canvas(24, 11)
    for lx in (4, 8, 14, 18):
        c.rect(lx, 0, 2, 2, CRAB)
    c.rect(2, 2, 20, 9, CRAB)
    c.rig = {"face": (0, 2), "head": (0, 9)}
    return c


def _startle():
    """The body jumps faster than its legs."""
    c = Canvas(16, 24)
    c.rect(0, 0, 16, 11, CRAB)
    for lx in LEGS:
        c.rect(lx, 20, 2, 4, CRAB)
    c.rig = {"face": (0, 18), "head": (0, 24)}
    return c


def _skate():
    """Gliding on one leg, the other one stretched out behind; white skates."""
    c = Canvas(32, 18)
    c.rect(8, 0, 16, 8, CRAB).rect(9, 8, 14, 2, CRAB).rect(11, 10, 11, 2, CRAB).rect(8, 0, 2, 9, CRAB_M).rect(9, 9, 2, 1, CRAB_M)
    c.rect(4, 10, 7, 2, CRAB).rect(3, 9, 3, 2, CRAB_M).rect(1, 8, 3, 3, PAPER).rect(0, 7, 1, 5, FOG)
    for x in (14, 19):
        c.rect(x, 12, 2, 3, CRAB).rect(x, 15, 3, 2, PAPER).rect(x - 1, 17, 5, 1, FOG)
    c.rig = {"face": (1, 12), "head": (0, 18)}
    return c


def _ball(k):
    """Rolled up, a quarter turn per picture; the engine mirrors them into a full turn."""
    c = Canvas(16, 14)
    c.rect(4, 0, 8, 14, CRAB).rect(2, 1, 12, 12, CRAB).rect(1, 3, 14, 8, CRAB)
    if k == 0:
        c.rect(4, 3, 2, 3, INK).rect(10, 3, 2, 3, INK)
        for x in (3, 6, 9, 12):
            c.rect(x, 11, 1, 2, CRAB_M)
    else:
        c.rect(10, 2, 3, 2, INK).rect(10, 9, 3, 2, INK)
        for y in (3, 5, 8, 10):
            c.rect(2, y, 2, 1, CRAB_M)
    c.rig = {"face": (0, 6), "head": (0, 14)}
    return c


def _puddle():
    """Too hot."""
    c = Canvas(32, 6)
    c.rect(8, 0, 16, 2, CRAB).rect(5, 1, 22, 2, CRAB).rect(2, 3, 28, 2, CRAB).rect(0, 4, 32, 1, CRAB).rect(3, 5, 24, 1, CRAB_M).rect(27, 3, 3, 1, CRAB)
    c.rig = {"face": (0, 1), "head": (0, 6)}
    return c


BODIES = [
    Anim("CLAWD_STAND", STAND, 1, HOLD, split=11, fixed=SKIN),
    Anim("CLAWD_WALK", WALK, 4, PINGPONG, split=11, fixed=SKIN),
    Anim("CLAWD_JUMP", JUMP, 1, HOLD, split=11, fixed=SKIN),
    Anim("CLAWD_DUCK", [_duck(0), _duck(1)], 4, LOOP, split=6, fixed=SKIN),
    Anim("CLAWD_FLAT", _flat(), 1, HOLD, split=9, fixed=SKIN),
    Anim("CLAWD_SIT", crab(13, legs=(1, 1, 1, 1), dy=1), 1, HOLD, split=11, fixed=SKIN),
    Anim("CLAWD_DANGLE", [crab(17, legs=(5, 4, 5, 4), slant=(0, -1, -1, -1)), crab(17, legs=(4, 5, 4, 5), slant=(1, 1, 1, 0))], 3, LOOP, split=11, fixed=SKIN),
    Anim("CLAWD_STARTLE", _startle(), 1, HOLD, split=10, fixed=SKIN),
    Anim("CLAWD_SKATE", _skate(), 1, HOLD, split=11, fixed=SKIN),
    Anim("CLAWD_BALL", [_ball(0), _ball(1)], 3, HOLD, fixed=SKIN),
    Anim("CLAWD_PUDDLE", _puddle(), 1, HOLD, split=3, fixed=SKIN),
]

# --- arms: rectangles beside or in front of the body ------------------------------------------------------------------------------
# (off, row, w, h, front): off = px from the edge of the body outwards (negative: over the body), row = px below the top of the head;
# front = 1: before the body, one shade darker. The hand (where things are held) is the outer end, or the upper end of a raised arm.
ARMS = {
    "OUT": (0, 4, 4, 4, 0), "UP": (-4, -4, 4, 4, 0), "CORNER": (-1, -3, 4, 4, 0), "SHOULDER": (0, -1, 4, 4, 0), "LOW": (0, 6, 4, 4, 0), "TAP": (0, 8, 4, 4, 0), "DOWN": (0, 6, 3, 6, 0),
    "LONG": (0, 4, 7, 4, 0), "LONGLOW": (0, 7, 6, 4, 0), "ELBOW": (0, 5, 2, 4, 0), "MOUTH": (-6, 6, 5, 4, 1), "CHEEK": (-6, 5, 4, 4, 1), "CHIN": (-5, 7, 5, 3, 1), "HOLD": (-5, 8, 5, 3, 1), "FLOOR": (0, 5, 5, 4, 0), "HIDE": (-6, 6, 4, 2, 0),
}
ARM = list(ARMS)

# --- eyes: 6 x 5 pixels each, the right one is the mirror image unless a second picture is given ------------------------------
KEY = {".": None, "#": INK, "R": RED, "r": ROSE, "b": BLUSH, "Y": LEMON, "G": GOLD, "O": OCHRE, "a": AZURE, "p": PALE, "w": WHITE, "c": GLOW_C, "L": CRAB_L}
EYES = [
    ("OPEN", ("......", "..##..", "..##..", "......", "......")),
    ("BLINK", ("......", "......", "..##..", "......", "......")),
    ("NAP", ("......", "......", ".####.", "......", "......")),
    ("WIDE", ("..##..", "..##..", "..##..", "......", "......")),
    ("HAPPY", ("......", "..##..", ".#..#.", "......", "......")),
    ("SHY", ("......", "..##..", ".#..#.", "......", ".bb...")),
    ("GROOVE", ("......", ".#..#.", "..##..", "......", "......")),
    ("EFFORT", (".##...", "...##.", ".##...", "......", "......")),
    ("CROSS", ("#...#.", ".#.#..", "..#...", ".#.#..", "#...#.")),
    ("DIZZY", (".####.", "#....#", "#.##.#", "#.#..#", "..###.")),
    ("DIZZY2", (".###..", "#..#.#", "#.##.#", "#....#", ".####.")),
    ("HEART", ("RR.RR.", "RRRRR.", "RRRRR.", ".RRR..", "..R...")),
    ("STAR", ("..Y...", "YYYYY.", ".YYY..", "YY.YY.", "......")),
    ("COIN", (".GGG..", "GYYGO.", "GYGGO.", "GGGGO.", ".OOO..")),
    ("CRY", ("......", ".####.", "..##..", "..aa..", "..aa..")),
    ("SAD", ("......", "...#..", "..##..", ".###..", "......")),
    ("ANGRY", ("......", ".#....", ".###..", ".###..", "......")),
    ("BORED", ("......", ".####.", "..##..", "......", "......")),
    ("SHOCK", ("......", ".www..", ".w#w..", ".www..", "......")),
    ("WINK", ("......", "..##..", "..##..", "......", "......"), ("......", "..##..", ".#..#.", "......", "......")),
    ("ZERO", (".###..", "#...#.", "#...#.", "#...#.", ".###..")),
    ("MAGIC", ("..cc..", ".cwwc.", ".cwwc.", "..cc..", "......")),
    ("JACK", ("..Y...", "..YY..", ".YYYY.", "......", "......")),
    ("LENS", ("......", "......", ".####.", "......", "......"), ("......", ".####.", ".####.", ".####.", ".####.")),
    ("PATCH", ("......", "..##..", "..##..", "......", "......"), ("#..#..", ".####.", ".####.", "..##..", "......")),
]


def _eyes(left, right=None):
    c = Canvas(16, 5)
    for y in range(5):
        for x in range(6):
            c.set(x, y, KEY[left[y][x]]).set(15 - x, y, KEY[(right or left)[y][x]])
    return c


EYE = [e[0] for e in EYES]
EYE_FRAMES = [_eyes(*e[1:]) for e in EYES]

_ref, _all = Canvas(24, 16), Canvas(24, 16).paste(STAND, 4, 0).paste(EYE_FRAMES[0], 4, 1).rect(0, 4, 4, 4, CRAB).rect(20, 4, 4, 4, CRAB)
for _y, _row in enumerate(REFERENCE):
    for _x, _ch in enumerate(_row):
        if _ch != ".":
            _ref.rect(_x * 2, _y * 2, 2, 2, CRAB if _ch == "#" else INK)
assert _all.px == _ref.px, "standing he must look exactly like the reference"

# --- mouths, only for the moments that need one: o, yawn, song, tongue --------------------------------------------------------
_K = {".": None, "k": INK, "R": RED, "r": ROSE, "W": WINE}
MOUTHS = [Canvas.ascii(m, _K) for m in (("........", "...kk...", "...kk...", "........"), ("..kkkk..", "..kWWk..", "..kRRk..", "..kkkk.."), ("........", "..kkkk..", "...kk...", "........"), ("........", "..kkkk..", "....rr..", "....rr.."))]


ANIMS = BODIES + [
    Anim("CLAWD_EYES", EYE_FRAMES, 1, HOLD, strip=True, at=(0, 6)),
    Anim("CLAWD_MOUTH", MOUTHS, 1, HOLD, at=(0, 10)),
]
CONSTS = {"EYE_" + n: i for i, n in enumerate(EYE)} | {"ARM_" + n: i for i, n in enumerate(ARM)}
# two words per arm pose: {off[5:0], row[5:0]} and {front, h[3:0], w[3:0]}
TABLES = {"ARMS": [v for off, row, w, h, front in ARMS.values() for v in ((off & 63) << 6 | row & 63, front << 8 | h << 4 | w)]}
