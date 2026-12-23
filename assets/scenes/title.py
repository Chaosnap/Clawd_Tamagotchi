"""Title: the beach at night, made of the tiles of the beach."""
from palette import *  # noqa: F401,F403
from pixart import Scene
from scenes.beach import SEA_HORIZON, lighthouse, shore

SCENE = s = Scene("TITLE", 15, 20, 12)
s.bg = {"mode": 1, "a": 80, "b": 12, "c": 0x8000 | SEA | NAVY << 6}
s.hills, s.look = SEA_HORIZON, {HILLN: (30, 52, 84), HILLF: (28, 40, 74), SKY0: (20, 20, 48), SKY1: (34, 32, 70), SKY2: (60, 48, 92), SKY3: (96, 66, 104), SKY4: (150, 92, 104)}
c = s.back
shore(c, 0, 160, 152)
lighthouse(c, 112)
s.solid_rect(0, 10, 19, 2)
for n, x in (("FLOOR", 56), ("LIGHTHOUSE", 124)):
    s.spot(n, x, 80)
s.spot("LAMP", 124, 15)
