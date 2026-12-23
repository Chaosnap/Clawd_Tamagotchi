"""Bug Hunt: floating boards around the kernel."""
from palette import *  # noqa: F401,F403
from pixart import Scene
from scenes.common import LADDER, art
from scenes.outdoor import PCB, ground

SCENE = s = Scene("ARENA", 11, 20, 12)
s.bg = {"mode": 4, "a": INK | NIGHT << 6, "b": WAT0, "c": 0}
c = s.back
ground(c, kind=PCB)


def board(tx, ty, n):
    x, y = tx * 8, ty * 8
    for i in range(n):
        c.rect(x + i * 8, y, 8, 1, GOLD).rect(x + i * 8, y + 1, 8, 3, MOSS).rect(x + i * 8, y + 4, 8, 1, FOREST).rect(x + i * 8 + 2, y + 5, 4, 1, SILVER).set(x + i * 8 + 3, y + 2, GOLD)
    s.platform_rect(tx, ty, n)


board(1, 7, 6), board(13, 7, 6), board(6, 4, 8)
for x, y0 in ((1, 7), (18, 7)):
    for y in range(y0, 10):
        c.paste(LADDER, x * 8, y * 8)
SCREEN = art("2222222222222222", "2333333333333332", "23kkkkkkkkkkkk32", "23k!kkk!kkkkkk32", "23kk!k!kkkkkkk32", "23kkk!kkk!!!!k32", "23kk!k!kkkkkkk32", "23k!kkk!kkkkkk32", "23kkkkkkkkkkkk32", "2333333333333332",
             "2222222222222222", "......2222......", "......2222......", "....33333333....", "....22222222....", "................")
for x, y in ((24, 40), (120, 40), (48, 16), (96, 16)):
    c.paste(SCREEN, x, y)
c.paste(art("..4.4.4.4.4.4...", ".33333333333333.", ".31111111111113.", "43111111111111 4".replace(" ", "3"), ".31~~~~~~~~1113.", "4311111111111134", ".31+++++111113..", "4311111111111134", ".31****11111113.", "4311111111111134", ".31111111111113.", "4333333333333334",
             "..4.4.4.4.4.4...", ".oooooooooooooo.", ".wwwwwwwwwwwwww.", ".bbbbbbbbbbbbbb."), 72, 64)

s.solid_rect(0, 10, 20, 2)
for n, x, y in (("CORE", 80, 80), ("SPAWN0", 32, 56), ("SPAWN1", 128, 56), ("SPAWN2", 56, 32), ("SPAWN3", 104, 32), ("FLOOR", 48, 80)):
    s.spot(n, x, y)
