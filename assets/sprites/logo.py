"""CLAWD.OS in blocks of 4 x 4 pixels, lit from above. The letters are sprites: on the title screen they drop in and bounce."""
from palette import CRAB, CRAB_D, CRAB_H, CRAB_L, CRAB_M
from pixart import Anim, Canvas, HOLD

FONT = {"C": ("####", "#...", "#...", "#...", "####"), "L": ("#..", "#..", "#..", "#..", "###"), "A": ("####", "#..#", "####", "#..#", "#..#"), "W": ("#...#", "#...#", "#.#.#", "#####", ".#.#."),
        "D": ("###.", "#..#", "#..#", "#..#", "###."), "DOT": (".", ".", ".", ".", "#"), "O": ("####", "#..#", "#..#", "#..#", "####"), "S": ("####", "#...", "####", "...#", "####")}


def letter(rows):
    w = len(rows[0]) * 4
    c = Canvas((w + 7) // 8 * 8, 21)
    x0 = (c.w - w) // 2
    on = lambda bx, by: 0 <= by < 5 and 0 <= bx < len(rows[0]) and rows[by][bx] == "#"
    for by in range(5):
        for bx in range(len(rows[0])):
            if on(bx, by):
                x, y = x0 + bx * 4, by * 4
                c.rect(x, y, 4, 4, CRAB)
                if not on(bx, by - 1):
                    c.hline(x, y, 4, CRAB_H).hline(x, y + 1, 4, CRAB_L)
                if not on(bx, by + 1):
                    c.hline(x, y + 3, 4, CRAB_M).hline(x, y + 4, 4, CRAB_D)
    return c


ANIMS = [Anim("LOGO_" + n, letter(r), 1, HOLD) for n, r in FONT.items()]
