"""Places that scripts fill: the circuit board, the glass tank, the race track."""
from palette import *  # noqa: F401,F403
from pixart import Scene


def framed(name, number, fill, line, light, dark):
    """a frame one tile wide around an empty field; both frames share their graphics"""
    s = Scene(name, number, 20, 12)
    s.bg = {"mode": 0, "a": fill}
    c = s.back
    c.rect(0, 0, 160, 96, dark).rect(1, 1, 158, 94, line).hline(1, 1, 158, light).vline(1, 1, 94, light).rect(5, 5, 150, 86, dark).rect(6, 6, 148, 84, None)
    c.set(3, 3, dark).set(156, 3, dark).set(3, 92, dark).set(156, 92, dark)
    return s


BOARD = framed("BOARD", 13, FOREST, GOLD, LEMON, OCHRE)
TANK = framed("TANK", 14, INK, STEEL, FOG, SLATE)
TRACK = Scene("TRACK", 12, 64, 12)
TRACK.wrap, TRACK.bg = True, {"mode": 1, "a": 80, "b": 21, "c": 0x8000 | MOSS | FOAM << 6}
MINE = Scene("MINE", 8, 64, 48)
MINE.bg = {"mode": 3, "a": INK | NIGHT << 6, "b": 60 << 8 | 10, "c": NIGHT}
SCENES = [BOARD, TANK, TRACK, MINE]
