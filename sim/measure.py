#!/usr/bin/env python3
"""Measures the game on the simulated chip: how busy the machine is, how large the pictures are, how many of them a serial line of 2 Mbaud carries.
   sim/remote.sh -- python3 sim/measure.py [--lang zh|en]        prints a table; needs build/sim (sim/run.sh builds it)"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bots import Chip, cabinet, use                          # noqa: E402

N = 60                                                       # ticks per measurement: two seconds of the world


def rain(c):
    c.do("; ".join(f"poke air[{i}] 511" for i in range(32)) + "; poke cloud 255; until rain > 2 60")


def room(c):
    c.place(0, 60)


def alone(c):
    c.place(1, 74)
    c.do("poke idle 9999; ticks 20")


def walk(c):
    c.place(5, 60)
    c.hold("right")
    c.tick(20)


def storm(c):
    c.place(6, 60)
    c.do("poke minute 1300")
    rain(c)
    c.hold("right")
    c.tick(20)


def runner(c):
    cabinet(c, 0)
    c.tick(2)


def mine(c):
    c.place(6, 588)
    use(c, "ACT_MINE")
    c.do("until scene == 2 200; until go_m == 0 90; ticks 40")
    c.hold("right")
    c.tick(30)
    c.hold("space", "down")
    c.tick(20)


def tank(c):
    c.place(3, 142)
    use(c, "ACT_TANK")
    c.do("until scene == 2 90; until go_m == 0 90; ticks 12")
    c.hold("space", "right")                                 # sand, then lava and water on top of it
    c.tick(50)
    c.hold()
    for _ in range(3):
        c.tap("c", 1)
        c.tick()
    c.hold("space", "left")
    c.tick(50)
    c.hold()
    for _ in range(11):
        c.tap("c", 1)
        c.tick()
    c.hold("space", "right")
    c.tick(20)


def title(c):
    c.do("poke want_title 1; ticks 100")


SCENES = {"In his room": room, "Writing code on his own": alone, "Walk through the garden": walk, "Night storm in the forest": storm, "Crab Runner": runner, "Silicon Miner, digging down": mine, "Particle Sandbox, lava and water": tank, "Title picture": title}
HEAD = ["scene", "entities", "scripts", "particles", "creatures", "cells", "world, all", "of a tick", "picture", "live particles", "bytes per picture", "pictures per second at 2 Mbaud"]


def numbers(c):
    s = c.do("stats")[0]
    v = {k: int(x) for k, x in re.findall(r"(ENT|CPU|PART|LIFE|CA|COMP) (\d+)", s)}
    m = re.match(r"(\d+) ticks, (\d+) frames, (\d+) bytes per frame, world busy (\d+) clocks on average, (\d+) at most", s)
    return v, *map(int, m.groups())


def measure(name):
    c = Chip(name)
    SCENES[name](c)
    c.do("every 1; ticks 4; stats")
    load = []
    for _ in range(N):                                       # the registers hold the last tick only
        c.tick()
        load.append(numbers(c))
    v = {k: max(x[0][k] for x in load) for k in load[0][0]}
    size = sum(x[2] * x[3] for x in load) // max(1, sum(x[2] for x in load))
    busy = max(x[5] for x in load)
    live = c.peek("PLIVE")
    c.do(f"baud 2000000; ticks 12; stats; ticks {N}")
    _, ticks, frames, *_ = numbers(c)
    row = [name] + [f"{v[k]:,}" for k in ("ENT", "CPU", "PART", "LIFE", "CA")] + [f"{busy:,}", f"{busy / 2666667:.1%}", f"{v['COMP']:,}", str(live), f"{size:,}", f"{frames * 30 / ticks:.0f}"]
    c.p.stdin.close()
    c.p.wait()
    return "| " + " | ".join(row) + " |"


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--one"]:
        print(measure(a[1]), flush=True)
        sys.exit()
    if subprocess.run(["bash", "sim/run.sh", "--lang", a[1] if a[:1] == ["--lang"] else "en", "-c", "ticks 1"], stdout=subprocess.DEVNULL).returncode:
        sys.exit(1)
    print("Clocks per tick (80 MHz: 2,666,667), the busiest tick of each kind\n")
    print("| " + " | ".join(HEAD) + " |\n|" + "---|" * len(HEAD), flush=True)
    jobs = [subprocess.Popen([sys.executable, __file__, "--one", n], stdout=subprocess.PIPE, text=True) for n in SCENES]
    bad = 0
    for j in jobs:
        print(j.communicate()[0].strip(), flush=True)
        bad |= j.returncode
    sys.exit(bad)
