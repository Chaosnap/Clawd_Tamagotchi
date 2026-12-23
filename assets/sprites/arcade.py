"""Actors of the mini games."""
from pixart import Anim, HOLD, LOOP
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

ANIMS = [
    Anim("CRATE", CRATE, 1, HOLD), Anim("CACTUS", CACTUS, 1, HOLD), Anim("BUG", BUG, 4, LOOP), Anim("HEISEN", HEISEN, 6, LOOP), Anim("FISHY", FISH, 5, LOOP), Anim("BAT", BAT, 4, LOOP), Anim("BOULDER", BOULDER, 1, HOLD), Anim("MOLE", MOLE, 1, HOLD),
    Anim("HOOK", HOOK, 1, HOLD), Anim("FLOAT", FLOAT, 1, HOLD), Anim("KEYCAP", KEYCAP, 1, HOLD),
]
