#!/usr/bin/env python3
"""Do the creatures really evolve? The reference model of life_engine (tb/ref/life.py) with the wildlife of the game, day after day.

  python3 sim/evolve.py [days] [seed]     a few seconds a day; every hour of the world one animal of each kind dies of old age and lost kinds move in again, as in game/world/gaia.pin
"""
import os
import random
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + "/tb/ref")
from life import Life

KINDS = {1: "big fish", 2: "butterflies", 5: "beetles"}
HOUR = 1800                                                   # ticks


def wildlife():
    """The table WILDLIFE of the script as numbers"""
    text = open(ROOT + "/game/world/gaia.pin", encoding="utf-8").read()
    text = re.sub(r"//.*", "", text[text.index("table WILDLIFE = {") + 18:text.index("table FOLK")])
    env = dict(LS_ON=1, LS_SCHOOL=2, LS_GROUND=4, LS_LIGHT=8, LS_ECO=16, LS_DAY=32, LS_NIGHT=64, LS_GLOW=128, M_GARDEN=5, M_FOREST=6, M_RIVER=7, M_BEACH=9,
               STEER=lambda w, c, a, g: g << 12 | a << 8 | c << 4 | w)
    env.update({n: 0 for n in re.findall(r"\bC_\w+", text)})
    v = eval("[" + text[:text.rindex("}")] + "]", env)
    return [v[i:i + 8] for i in range(0, len(v), 8)]


def run(days, seed, fished=False):
    rnd = random.Random(seed)
    w = Life(48)
    w.spec = wildlife()
    w.eco = 1
    for i in range(640, 1024):
        w.veg[i] = 90
    def settle(k, n):
        s = w.spec[k]
        w.queue += [(1, s[6] & 15, k, rnd.randint(s[2] + 20, s[3] - 20), s[4] + s[5] >> 1, rnd.getrandbits(12)) for _ in range(n)]
    for k, n in ((1, 5), (2, 6), (5, 8)):
        settle(k, n)
    log, came = [], 0
    for t in range(days * 24 * HOUR):
        if t % 10 == 0:
            for _ in range(9):
                x = 640 + rnd.randrange(384)
                w.veg[x] = min(200, max(8, w.veg[x] + 3))
        w.night = not 7 * HOUR <= t % (24 * HOUR) < 19 * HOUR
        if t % HOUR == 20 and t > HOUR:
            k = rnd.randrange(8)
            if k in KINDS and w.pop[k] < 3:
                settle(k, 3)
                came += 3
        if t % HOUR < 9 and t > HOUR:                          # one kind after another, two ticks for each question
            k = list(KINDS)[t % HOUR // 3]
            s = w.spec[k]
            if t % HOUR % 3 == 0:
                w.query = (rnd.randint(s[2] + 20, s[3] - 20), s[4], 1 << k, s[6] & 15)
            elif t % HOUR % 3 == 2 and w.pop[k] > 3 and w.near[0] != 0xFFFF:
                w.kill = w.near[0]
                if fished and k == 1:                          # somebody takes the biggest fish instead
                    w.kill = max((c["g"] >> 10, rnd.random(), i) for i, c in enumerate(w.c) if c and c["sp"] == 1)[2]
        w.tick(rnd.getrandbits(32), t)
        if t % (24 * HOUR) == HOUR // 2 or t == days * 24 * HOUR - 1:
            row = {}
            for k in KINDS:
                g = [c["g"] for c in w.c if c and c["sp"] == k]
                row[k] = (len(g), sorted(x & 7 for x in g), sum((x >> 3 & 1) + 2 * (x >> 4 & 1) for x in g) / max(1, len(g)), sum(x >> 10 for x in g) / max(1, len(g)))
            log.append((t / (24 * HOUR), row, w.births, w.deaths, came))
    return log


if __name__ == "__main__":
    days, seed = int((sys.argv + ["4"])[1]), int((sys.argv + ["", "1"])[2])
    for fished in (False, True):
        print("somebody takes the biggest fish every hour" if fished else "nobody fishes")
        for day, row, births, deaths, came in run(days, seed, fished):
            print(f"  day {day:4.1f}  births {births:4}  starved {deaths:3}  moved in {came:2}   " + "   ".join(
                f"{KINDS[k]} {n}: colours {''.join(map(str, hue))}, speed {speed:.1f}, size {size:.1f}" for k, (n, hue, speed, size) in row.items()), flush=True)
