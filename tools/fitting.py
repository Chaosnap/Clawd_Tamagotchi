#!/usr/bin/env python3
"""The fitting room: puts 小克 together from body, eyes, clothes, hat and tools the way the script `clawd/puppet.pin` does it.
   python3 tools/fitting.py            -> build/art/looks.png   (every costume and every expression)"""
import os
import sys

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "assets")]
import palette as P                                                     # noqa: E402
from pixart import Canvas, draw_posed, pose_word                        # noqa: E402
from sprites import clawd, wardrobe                                     # noqa: E402

LIB = {a.name: a for a in clawd.ANIMS + wardrobe.ANIMS}
try:
    from sprites import props
    LIB.update({a.name: a for a in props.ANIMS})
except ImportError:
    pass


def scene(c, x, y, more=(), **kw):
    look(c, x, y, **kw)
    for name, f, dx, height in more:
        draw_posed(c, LIB[name].frames[f], x + dx, y - height)
    return c


def look(c, x, y, body="CLAWD_STAND", frame=0, eyes="OPEN", wear=(), arms=("OUT", "OUT"), mouth=None, item=None, item_frame=0, tilt=0, sway=0, stretch=0, flip=False, skin=None, gaze=(0, 0), lift=0,
         item_flip=False):
    """Draws him with his feet at (x, y). wear: names of wearables in drawing order (BACK_* go behind the body)."""
    a = LIB[body]
    rig, k, y = a.rigs[frame], stretch, y - lift
    sgn = -1 if flip else 1
    lean = lambda height: sway * height >> 4
    tip = lambda dx: tilt * dx >> 4

    def put(anim, f, dx, height, own_sway=True, split=31, flipped=False):
        """dx, height: middle and lowest row relative to his feet"""
        pic = anim.frames[f]
        if skin:
            pic = pic.copy().recolor(skin) if anim.fixed == clawd.SKIN else pic
        draw_posed(c, pic, x + sgn * (dx + lean(height + (0 if own_sway else 2))), y - height + tip(dx), pose_word(tilt, sway if own_sway else 0, k if split < 31 else 0, split), flip != flipped)

    def worn(name, f=0):
        w = LIB[name]
        put(w, f, rig["head"][0] + w.at[0], rig["head"][1] + k - w.at[1])

    def arm(side, how):
        """draws a rectangle, returns the hand (dx, height)"""
        off, row, w, h, front = clawd.ARMS[how]
        half = 8 if a.w != 24 else 10 if body == "CLAWD_FLAT" else 9
        s = 1 if side else -1
        dx, height = s * (half + off + w / 2), rig["head"][1] + k - row
        left = x + int(sgn * (dx + lean(height - h // 2)) - w / 2)
        col = P.CRAB_M if front else P.CRAB
        c.rect(left, y - height + tip(int(dx)), w, h, (skin or {}).get(col, col))
        return (s * (half + off + (w if off > -4 and not front else w // 2)), height if row < 0 else height - h // 2)
    for n in wear:
        if n.startswith("BACK_"):
            worn(n)
    put(a, frame, 0, 0, split=a.split)
    for n in wear:
        if n.startswith("SUIT_"):
            worn(n)
    if eyes:
        put(LIB["CLAWD_EYES"], clawd.EYE.index(eyes), rig["face"][0] + gaze[0], rig["face"][1] + k - gaze[1], own_sway=False)
    if mouth is not None:
        worn("CLAWD_MOUTH", mouth)
    for n in wear:
        if not n.startswith(("BACK_", "SUIT_")):
            worn(n, 0)
    hand = [arm(i, how) if how else None for i, how in enumerate(arms)][1]
    if item:
        i = LIB[item]
        put(i, item_frame, hand[0] - i.at[0], hand[1] - i.at[1], flipped=item_flip)
    return c


FROG, BUNNY, BEAR, CAT, BEE = ({P.CRAB: a, P.CRAB_M: b, P.CRAB_D: b} for a, b in ((P.LEAF, P.SAGE), (P.WHITE, P.FOG), (P.WOOD, P.BARK), (P.STEEL, P.SLATE), (P.GOLD, P.OCHRE)))
LOOKS = [
    ("wizard", dict(wear=("SUIT_WIZARD", "HAT_WIZARD"), arms=("OUT", "CORNER"), eyes="MAGIC")), ("chef", dict(wear=("SUIT_APRON", "HAT_CHEF"), eyes="HAPPY")), ("mail", dict(wear=("BACK_MAIL", "HAT_MAIL"), body="CLAWD_WALK")),
    ("farmer", dict(wear=("HAT_STRAW",))), ("builder", dict(wear=("HAT_HARD",), arms=("OUT", "LONG"))), ("detective", dict(wear=("HAT_FEDORA",), eyes="LENS")), ("astronaut", dict(wear=("BACK_JETS", "SUIT_SPACE", "HAT_SPACE"))),
    ("diver", dict(wear=("HAT_DIVER",), eyes="WIDE")), ("pirate", dict(wear=("HAT_PIRATE",), eyes="PATCH")), ("dj", dict(wear=("HAT_PHONES",), eyes="GROOVE", arms=("SHOULDER", "SHOULDER"))), ("ninja", dict(wear=("HAT_NINJA",), body="CLAWD_WALK", eyes="ANGRY")),
    ("painter", dict(wear=("HAT_BERET",))), ("santa", dict(wear=("SUIT_BEARD", "HAT_SANTA"), eyes="HAPPY")), ("skater", dict(wear=("HAT_KNIT",), body="CLAWD_SKATE", arms=("SHOULDER", "SHOULDER"))), ("king", dict(wear=("BACK_CAPE", "HAT_CROWN"))),
    ("party", dict(wear=("HAT_PARTY",), arms=("UP", "UP"), eyes="HAPPY")), ("night", dict(wear=("HAT_NIGHT",), eyes="NAP", body="CLAWD_FLAT", arms=("FLOOR", "FLOOR"))), ("scholar", dict(wear=("GLASSES", "HAT_GRAD"))), ("viking", dict(wear=("HAT_VIKING",), eyes="ANGRY")),
    ("cowboy", dict(wear=("HAT_COWBOY",))), ("flower", dict(wear=("HAT_FLOWER",), eyes="SHY", arms=("CHEEK", "CHEEK"))), ("sprout", dict(wear=("HAT_SPROUT",))), ("angel", dict(wear=("BACK_WINGS", "HAT_HALO"), eyes="HAPPY")),
    ("imp", dict(wear=("HAT_HORNS",), eyes="ANGRY")), ("box", dict(wear=("HAT_BOX",))), ("boss", dict(wear=("SUIT_CHAIN", "SHADES"))), ("hero", dict(wear=("BACK_CAPE", "SUIT_CAPE"), arms=("OUT", "UP"))), ("scarf", dict(wear=("SUIT_SCARF", "HAT_KNIT"))),
    ("frog", dict(wear=("EARS_FROG",), skin=FROG)), ("cat", dict(wear=("BACK_TAIL", "EARS_CAT"), skin=CAT)), ("bunny", dict(wear=("EARS_BUNNY",), skin=BUNNY)), ("bear", dict(wear=("EARS_BEAR",), skin=BEAR)),
    ("bee", dict(wear=("BACK_BEE", "SUIT_BEE", "EARS_BEE"), skin=BEE)), ("dino", dict(wear=("EARS_DINO",), skin=FROG)), ("pumpkin", dict(wear=("SUIT_PUMPKIN", "HAT_SPROUT"), eyes="JACK")), ("ghost", dict(wear=("SUIT_SHEET",))),
    ("tie", dict(wear=("SUIT_TIE", "GLASSES"))), ("shiny", dict(wear=("SUIT_HOLO",))),
]
_POSE = {"CLAWD_FLAT": [dict(eyes="NAP", arms=("FLOOR", "FLOOR"))], "CLAWD_STARTLE": [dict(eyes="SHOCK", arms=("SHOULDER",) * 2)], "CLAWD_BALL": [dict(eyes=None, arms=(None, None))],
         "CLAWD_DANGLE": [dict(eyes="EFFORT", arms=("LOW", "SHOULDER")), dict(eyes="EFFORT", arms=("SHOULDER", "LOW"))], "CLAWD_PUDDLE": [dict(arms=(None, None))], "CLAWD_SIT": [dict(arms=("LOW", "LOW"))],
         "CLAWD_JUMP": [dict(arms=("LOW", "LOW")), dict(arms=("SHOULDER", "SHOULDER"))], "CLAWD_SKATE": [dict(arms=("SHOULDER", "SHOULDER"))]}
BODIES = [(a.name[6:].lower() + (str(f) if len(a.frames) > 1 else ""), dict(body=a.name, frame=f, **_POSE.get(a.name, [{}])[f % len(_POSE.get(a.name, [{}]))])) for a in clawd.BODIES for f in range(len(a.frames))]
BODIES += [("arm " + n.lower(), dict(arms=(n, n))) for n in clawd.ARM]
DOING = [        # body, eyes, clothes, thing in the hand (name, picture), extra pictures (name, picture, dx, height)
    ("code", dict(arms=("TAP", "LOW"), gaze=(0, -1), more=(("KEYBOARD", 0, 0, 0), ("TERMWIN", 0, 0, 20)))), ("coffee", dict(arms=("OUT", "OUT"), item="MUG")), ("read", dict(arms=("HOLD", "HOLD"), gaze=(0, 1), wear=("GLASSES",), more=(("BOOK", 0, 0, 0),))),
    ("cook", dict(wear=("SUIT_APRON", "HAT_CHEF"), item="PAN", more=(("PANCAKE", 0, 20, 18),))), ("solder", dict(arms=("TAP", "LOW"), item="IRON", item_flip=True, eyes="BORED")), ("water", dict(wear=("HAT_STRAW",), item="CAN", item_frame=1)),
    ("fish", dict(arms=("OUT", "LONG"), item="ROD", item_frame=1)), ("dig", dict(arms=("OUT", "UP"), wear=("HAT_HARD",), item="PICK", eyes="EFFORT")), ("dig2", dict(arms=("OUT", "LONGLOW"), stretch=-2, wear=("HAT_HARD",), item="PICK", item_frame=1, eyes="EFFORT")),
    ("catch", dict(arms=("OUT", "LONG"), item="NET", item_frame=1, eyes="WIDE")), ("paint", dict(wear=("HAT_BERET",), item="BRUSH", more=(("PALETTE", 0, -15, 4),))), ("music", dict(arms=("HOLD", "LOW"), eyes="GROOVE", more=(("UKULELE", 0, 2, 2),))),
    ("cast", dict(arms=("SHOULDER", "SHOULDER"), wear=("SUIT_WIZARD", "HAT_WIZARD"), eyes="MAGIC", item="STAFF", more=(("CIRCLE", 0, 0, -3),))), ("wand", dict(item="WAND", eyes="STAR", tilt=2)), ("search", dict(wear=("HAT_FEDORA",), eyes="LENS", more=(("LENS", 0, 6, 2),))),
    ("bubbles", dict(item="BUBBLER", arms=("OUT", "CORNER"), more=(("BUBBLE", 0, 22, 18),))), ("idea", dict(arms=("OUT", "UP"), eyes="HAPPY", item="BULB", item_frame=1, tilt=-2)), ("juggle", dict(arms=("SHOULDER", "OUT"), gaze=(0, -1), more=(("BALLS", 0, -10, 24), ("BALLS", 1, 0, 31), ("BALLS", 2, 9, 25)))),
    ("skate", dict(arms=("SHOULDER", "SHOULDER"), more=(("BOARD", 0, 0, 0),), lift=6, tilt=-2, sway=3)), ("kite", dict(arms=("OUT", "CORNER"), gaze=(1, -1), more=(("KITE", 0, 17, 26),))), ("rain", dict(item="UMBRELLA", arms=("OUT", "UP"))), ("gaze", dict(more=(("SCOPE", 0, 17, 0),), gaze=(2, -1), eyes="WIDE")),
    ("play", dict(arms=("HOLD", "HOLD"), gaze=(0, 1), more=(("PAD", 0, 0, 4),))), ("sing", dict(item="MIKE", arms=("SHOULDER", "CHIN"), eyes="GROOVE", mouth=0, more=(("EMOTE", 6, 14, 16),))), ("gift", dict(body="CLAWD_WALK", arms=("UP", "UP"), eyes="HAPPY", wear=("HAT_SANTA",), more=(("GIFT", 0, 0, 26),))),
    ("cup trick", dict(arms=("SHOULDER", "SHOULDER"), more=(("MUG", 0, 0, 16),), gaze=(0, -1))), ("sleep", dict(body="CLAWD_FLAT", arms=("FLOOR", "FLOOR"), eyes="NAP", wear=("HAT_NIGHT",), more=(("EMOTE", 8, 14, 14), ("EMOTE", 9, 19, 21)))), ("low", dict(arms=("DOWN", "DOWN"), stretch=-1, eyes="BORED", more=(("BATTERY", 0, 0, 18),))),
    ("dizzy", dict(eyes="DIZZY", sway=3, more=(("STARS", 0, 2, 19),))), ("birthday", dict(arms=("MOUTH", "MOUTH"), wear=("HAT_PARTY",), eyes="STAR", more=(("CAKE", 0, 16, 0),))), ("balloon", dict(arms=("OUT", "UP"), item="BALLOON", eyes="HAPPY", lift=6)), ("ha!", dict(body="CLAWD_STARTLE", arms=("SHOULDER", "SHOULDER"), eyes="SHOCK", more=(("EMOTE", 0, 0, 27),))),
]


def board(items, columns, cw, ch, bg):
    rows = -(-len(items) // columns)
    c = Canvas(columns * cw, rows * ch, bg)
    for i, (name, kw) in enumerate(items):
        x, y = i % columns * cw, i // columns * ch
        scene(c, x + cw // 2, y + ch - 10, **kw)
        c.text(x + max(1, (cw - 4 * len(name)) // 2), y + ch - 7, name.upper(), P.UMBER)
    return c


if __name__ == "__main__":
    out = os.path.join(ROOT, "build", "art")
    os.makedirs(out, exist_ok=True)
    board(LOOKS, 8, 40, 46, P.TAN).save_png(os.path.join(out, "looks.png"), 4)
    board(BODIES, 9, 36, 36, P.TAN).save_png(os.path.join(out, "bodies.png"), 4)
    board(DOING, 8, 52, 56, P.TAN).save_png(os.path.join(out, "doing.png"), 3)
    board([(n.lower(), dict(eyes=n)) for n in clawd.EYE], 8, 32, 28, P.TAN).save_png(os.path.join(out, "eyes.png"), 5)
