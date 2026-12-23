"""Actors of the mini games."""
from pixart import Anim, Canvas, HOLD, LOOP
from palette import *  # noqa: F401,F403
from scenes.common import art

CRATE = art("bbbbbbbbbbbbbbbb", "boooooooooooooob", "bobbbbbbbbbbbbob", "bobwwwwwwwwbbwob", "bobwwwwwwwbbwwob", "bobwwwwwwbbwwwob", "bobwwwwwbbwwwwob", "bobwwwwbbwwwwwob", "bobwwwbbwwwwwwob", "bobwwbbwwwwwwwob", "bobwbbwwwwwwwwob",
            "bobbbwwwwwwwwwob", "bobbwwwwwwwwwwob", "bobbbbbbbbbbbbob", "boooooooooooooob", "bbbbbbbbbbbbbbbb")
CACTUS = art("......SS........", ".....SLLS.......", ".....SLMS..rr...", ".....SLMS..SS...", ".rr..SLMS.SLMS..", ".SS..SLMS.SLMS..", "SLMS.SLMS.SLMS..", "SLMS.SLMSSSLMS..", "SLMS.SLMSLLMS...", "SLMSSSLMSMMS....", ".SLLLLLMSS......", "..SMMMLMS.......",
             "...SSSLMS.......", ".....SLMS.......", ".....SLMS.......", ".....SLMS.......", "....tttttt......", "...tssssstt.....")
BUG = [art(".k....k.........", "..k..k..........", "..SSSS..........", ".SkSSkS.........", ".SLLLLSSSSSS....", "..SSSSLLLLLLS...", "k.kSLLLLkLLLLSk.", ".k.kSLLLLLLLS.k.", "..k.k.kSSk.k.k..", ".k..k..k.k..k.k."),
       art("..k..k..........", "..k..k..........", "..SSSS..........", ".SkSSkS.........", ".SLLLLSSSSSS....", "..SSSSLLLLLLS...", ".kkSLLLLkLLLLSkk", "k..kSLLLLLLLSk..", ".k..k.kSSk..k.k.", "..k..k.k..k..k..")]
HEISEN = [art("....gggggg......", "..ggvvvvvvgg....", ".gvv66vv66vvg...", ".gvv6kvv6kvvg...", "gvvvvvvvvvvvvg..", "gvvvkkkkkkvvvg..", "gvvvvvvvvvvvvg..", ".gvvvvvvvvvvg...", ".g.gg.gg.gg.g...", ".g..g..g..g.g..."),
          art("....gggggg......", "..ggvvvvvvgg....", ".gvvvvvvvvvvg...", ".gvv66vv66vvg...", "gvvv6kvv6kvvvg..", "gvvvvvvvvvvvvg..", "gvvvvkkkkvvvvg..", ".gvvvvvvvvvvg...", "..g.gg.gg.gg.g..", "...g..g..g..g...")]
FISH = [art("......AAAA......", "...AAAppppAA..AA", ".AAAAAppppAAAAAA", "AAkAAppppppAAAA.", "AAAAApppppppAAA.", ".AAAppppppAAAAAA", "...AAppppAA...AA", "......AA........"),
        art("......AAAA......", "...AAAppppAA..A.", ".AAAAAppppAAAAA.", "AAkAAppppppAAAAA", "AAAAApppppppAAAA", ".AAAppppppAAAAA.", "...AAppppAA...A.", "......AA........")]
BAT = [art("gg............gg", "ggg..g....g..ggg", ".gggggllllgggggg", "..ggggl!l!lgggg.".replace("l!l!l", "l!!l")[:16], "...ggglllllggg..", ".....gl66lgg....", "......llll......"), art("................", "......g....g....", ".....gllllg.....", "..gggl!!llggg...", ".ggggllllllgggg.", "gggg.gl66lg.gggg", "gg....llll....gg")]
BOULDER = art("..5444..", ".544433.", "54444333", "44443433", "44433332", "44343322", ".333322.", "..2222..")
MOLE = art("......dddd......", "....dddddddd....", "...dd6kddk6dd...", "...dddrrrrddd...", "..dddddrrddddd..", "..sddddddddds...", ".sssddddddsss...", "bbbbbbbbbbbbbbbb")
HOOK = art("...4....", "...4....", "...4....", "...4..4.", ".4.4..44", ".4....4.", ".44..44.", "..4444..")
FLOAT = art("...6....", "..RRR...", ".RRRRR..", ".66666..", "..666...", "...3....")
KEYCAP = art(".555555555555...", "55666666666655..", "566666666666654.", "566666666666654.", "566666666666654.", "566666666666654.", "566666666666654.", "556666666666554.", ".4555555555544..", "..44444444444...")


# ---- parts of the circuit puzzle, 16 x 16, drawn over the wires of a cell. The two wires that a gate combines come from above and
# from below, its answer leaves to the right. The signs are those of the IEC: & both, >=1 at least one, =1 exactly one.
def _bulb(on):
    c = Canvas(16, 16)
    for y, (x, w) in enumerate(((5, 6), (4, 8), (3, 10), (2, 12), (2, 12), (2, 12), (2, 12), (2, 12), (2, 12), (3, 10), (4, 8), (5, 6))):
        c.hline(x, y + 2, w, OCHRE if on else INK)
        if 0 < y < 11:
            c.hline(x + 1, y + 2, w - 2, GLOW_Y if on else SLATE)
    if on:
        c.rect(5, 4, 6, 8, BUTTER).rect(4, 5, 8, 6, BUTTER).rect(6, 5, 4, 5, WHITE).rect(5, 6, 6, 3, WHITE)
        for x, y in ((2, 2), (13, 2), (2, 13), (13, 13)):
            c.set(x, y, GLOW_Y)
    else:
        c.rect(5, 5, 2, 1, STEEL).rect(4, 6, 2, 2, STEEL).set(5, 5, SILVER).hline(6, 9, 4, STEEL).set(6, 8, STEEL).set(9, 8, STEEL)
    return c


def _switch(on):
    c = Canvas(16, 16).rect(2, 3, 12, 10, INK).rect(3, 4, 10, 8, SILVER).hline(3, 4, 10, FOG).hline(3, 11, 10, STEEL).rect(4, 6, 8, 4, INK)
    c.rect(8 if on else 4, 6, 4, 4, GLOW_Y if on else STEEL).hline(8 if on else 4, 6, 4, WHITE if on else FOG)
    return c


def _gate(*sign):
    c = Canvas(16, 16).rect(7, 0, 2, 3, STEEL).vline(7, 0, 3, SILVER).rect(7, 13, 2, 3, STEEL).vline(7, 13, 3, SILVER).rect(14, 7, 2, 2, STEEL).hline(14, 7, 2, SILVER)
    c.rect(2, 3, 12, 10, INK).rect(3, 4, 10, 8, SLATE).hline(3, 4, 10, STEEL)
    c.paste(art(*sign), 3, 5)
    return c


def _ring(c):
    """the answer turned round"""
    return c.copy().paste(art(".6.", "6k6", "6k6", ".6."), 13, 6)


def _corners():
    c = Canvas(16, 16)
    for x in (0, 15):
        for y in (0, 15):
            c.hline(x and 12, y, 4, WHITE).vline(x, y and 12, 4, WHITE)
    return c


PUZZLE = [_bulb(0), _bulb(1), _switch(0), _switch(1),
          _gate("...66.....", "..6..6....", "...66.....", "..6..6.6..", "..6...6...", "...666.6.."), _gate("66.....6..", "..66..66..", "66.....6..", ".......6..", "6666...6..", "......666."),
          _gate(".......6..", ".6666.66..", ".......6..", ".6666..6..", ".......6..", "......666."),
          Canvas(16, 16).rect(3, 3, 10, 11, INK).rect(6, 1, 4, 2, INK).rect(7, 2, 2, 1, FOG).rect(4, 4, 8, 9, CRAB).rect(4, 4, 8, 3, OCHRE).vline(4, 4, 9, GOLD)
          .paste(art("..6.", ".66.", "6666", ".66.", ".6.."), 6, 7), _corners()]
PUZZLE += [_ring(c) for c in PUZZLE[4:7]]

ANIMS = [
    Anim("PUZZLE", PUZZLE, 1, HOLD, strip=True),
    Anim("CRATE", CRATE, 1, HOLD), Anim("CACTUS", CACTUS, 1, HOLD), Anim("BUG", BUG, 4, LOOP), Anim("HEISEN", HEISEN, 6, LOOP), Anim("FISHY", FISH, 5, LOOP), Anim("BAT", BAT, 4, LOOP), Anim("BOULDER", BOULDER, 1, HOLD), Anim("MOLE", MOLE, 1, HOLD),
    Anim("HOOK", HOOK, 1, HOLD), Anim("FLOAT", FLOAT, 1, HOLD), Anim("KEYCAP", KEYCAP, 1, HOLD),
]
