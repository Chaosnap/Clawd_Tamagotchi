#!/usr/bin/env python3
"""Preview sheets and moving previews of sprite modules.
   python3 tools/preview.py clawd [props ...]        -> build/art/<module>.png and .gif"""
import importlib
import os
import sys

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "assets")]
from pixart import *  # noqa


def moving(anims, path, scale=4, width=200, ticks=96, step=2, bg=P.TAN):
    """All animations of a module playing side by side, as the engine would play them."""
    place, x, y, lineh = [], 4, 4, 0
    for a in anims:
        if x + a.w + 6 > width:
            x, y, lineh = 4, y + lineh + 4, 0
        place.append((a, x, y))
        x += a.w + 6
        lineh = max(lineh, a.h)
    h, out = y + lineh + 4, []
    for t in range(0, ticks, step):
        c = Canvas(width, h, bg)
        for a, x, y in place:
            n = len(a.frames)
            f = t // (a.tpf if a.mode != HOLD else 12)
            if a.mode == PINGPONG and n > 1:
                f = f % (2 * n - 2)
                f = f if f < n else 2 * n - 2 - f
            elif a.mode == ONCE:
                f = min(n - 1, f % (n + 4))
            else:
                f %= n
            c.paste(a.frames[f], x, y)
        out.append(c)
    write_gif(path, out, [step] * len(out), scale, bg)


if __name__ == "__main__":
    for name in sys.argv[1:]:
        m = importlib.import_module("sprites." + name)
        sheet(m.ANIMS, os.path.join(ROOT, "build/art", name + ".png"), 4, 210)
        moving(m.ANIMS, os.path.join(ROOT, "build/art", name + ".gif"))
        print(name, "graphics rows:", sum(a.rows for a in m.ANIMS), " animations:", len(m.ANIMS))
