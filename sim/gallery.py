#!/usr/bin/env python3
"""Takes the pictures of the README from the simulated chip: what a terminal shows, decoded from the bytes that the FPGA sends.
   sim/remote.sh -g build/img -- python3 sim/gallery.py [--lang zh|en] [name ...]        needs Pillow; writes build/img/NAME_LANG.png, build/img/clawd_os.gif"""
import glob
import os
import shutil
import signal
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bots                                                  # noqa: E402
from bots import Chip, use                                   # noqa: E402

OUT, JOBS, LIMIT = "build/img", int(os.environ.get("JOBS", 8)), int(os.environ.get("LIMIT", 150))
lang = "en"


def dress(c, **clothes):
    c.do("; ".join(f"poke w_{k} {c.const(v) + 1}" for k, v in clothes.items()))


def snap(c, name):
    c.do(f"shot {OUT}/{name}_{lang}.png 6")


def film(c, name, ticks, step=3):
    """frames for the animation; every picture is sent while it runs"""
    if lang == "en":
        c.do(f"every 1; ticks 3; gif {OUT}/part_{name}.gif {ticks} {step} 4; every 60")


class Camera(Chip):
    """films what a bot plays: one picture every third tick, from the first to the last of its steps"""
    part, first, last, steps = "", 0, 0, 0

    def tick(self, n=1):
        for _ in range(n):
            on = lang == "en" and self.first <= self.steps < self.last
            if on and self.steps == self.first:
                self.do("every 1")
            self.do(f"gif {OUT}/part_{self.part}_{self.steps:04}.gif 1 1 4" if on and self.steps % 3 == 0 else "ticks 1")
            self.steps += 1
            if self.steps == self.last:
                self.do("every 60")


def played(name, bot, picture, part="", first=0, last=0):
    """a bot plays; one of the pictures that it takes anyway goes into the gallery"""
    Camera.part, Camera.first, Camera.last = part, first, last
    bots.Chip = Camera
    for old in glob.glob(f"build/shots/g_{name}[0-9x].png"):
        os.remove(old)                                        # of an earlier game
    bot("g_" + name)
    while not os.path.exists(f"build/shots/g_{name}{picture}.png") and picture:
        picture -= 1                                          # it was over before
    shutil.copy(f"build/shots/g_{name}{picture}.png", f"{OUT}/{name}_{lang}.png")


def sun(c, minute):
    c.do(f"poke minute {minute}; ticks 34")


def title(c):
    c.do("poke want_title 1; ticks 130")
    snap(c, "title")
    film(c, "1title", 60)


def room(c):
    sun(c, 1210)
    c.place(0, 60)
    dress(c, hat="A_HAT_NIGHT")
    use(c, "ACT_READ")
    c.do("ticks 40")
    snap(c, "room")


def studio(c):
    sun(c, 1290)
    c.place(1, c.const("S_STUDIO_DESK_X"))
    dress(c, hat="A_HAT_PHONES")
    use(c, "ACT_CODE")
    c.do("ticks 150; poke ENT[24].x 4800; ticks 2")          # Bolt, please do not stand in front of him
    snap(c, "studio")
    film(c, "2studio", 60)


def kitchen(c):
    sun(c, 700)
    c.place(2, c.const("S_KITCHEN_STOVE_X"))
    dress(c, hat="A_HAT_CHEF", suit="A_SUIT_APRON")
    c.do("poke bag[IT_EGG] 5; poke bag[IT_WHEAT] 5")
    use(c, "ACT_COOK")
    c.do("until ui_by != 0 60; ticks 10")
    c.tap("space")
    c.do("ticks 45")
    snap(c, "kitchen")


def garden(c):
    c.do("; ".join(f"poke plot[{i}] {(i // 3 + 1) | 3 << 3 | 1 << 5}" for i in range(12)))
    sun(c, 640)
    c.place(5, 190)
    dress(c, hat="A_HAT_STRAW")
    c.do("ticks 60")
    snap(c, "garden")
    c.hold("right")
    film(c, "3garden", 60)
    c.hold()


def storm(c):
    c.place(6, 150)
    dress(c, hat="A_HAT_FEDORA")
    c.do("poke minute 1330; poke gadgets 2; " + "; ".join(f"poke air[{i}] 511" for i in range(32)) + "; poke cloud 255; until rain > 2 60; ticks 40")
    c.hold("right")
    c.tick(24)
    film(c, "4storm", 60)
    c.hold()
    c.do("; ".join(f"poke air[{i}] 511" for i in range(32)) + "; poke cloud 255; until rain > 2 60; poke dice 13; until storm > 0 90; ticks 2")
    snap(c, "storm")


def river(c):
    c.place(7, 164)
    c.tap("right", 1)                                         # the camera looks where he looks
    dress(c, hat="A_HAT_COWBOY")
    c.do("poke dice 4; poke minute 1079; until ENT[37].flags != 0 60; ticks 150")
    snap(c, "river")


def shop(c):
    c.do("poke closet[0] -1; poke closet[1] -1; poke coins 640")
    sun(c, 900)
    c.place(4, 40)
    use(c, "ACT_CLOTHES")
    c.do("until ui_by != 0 60; ticks 10")
    for _ in range(3):
        c.tap("down")
        c.tick(4)
    snap(c, "shop")


def magic(c):
    c.do("poke spells 511")
    sun(c, 1300)
    c.place(5, 150)
    dress(c, hat="A_HAT_WIZARD", suit="A_SUIT_WIZARD")
    c.tap("c")
    c.do("until ui_by != 0 60; ticks 8")
    c.tap("up")
    c.tick(4)
    c.tap("up")
    c.tick(4)
    c.tap("space")
    c.do("ticks 105")
    snap(c, "magic")


def winter(c):
    c.do("poke day 14; poke minute 1010; " + "; ".join(f"poke air[{i}] 511" for i in range(32)) + "; poke cloud 200")
    c.place(5, 120)
    dress(c, hat="A_HAT_KNIT", suit="A_SUIT_SCARF")
    c.do("ticks 90")
    snap(c, "winter")


def die(c):
    c.do("poke story 3079")
    c.place(10, 150)
    c.do("ticks 60")
    snap(c, "die")


def talk(c):
    sun(c, 600)
    c.place(7, 132)
    dress(c, hat="A_HAT_BERET", suit="A_SUIT_SCARF")
    c.do("until near == 67 200")                             # Otto
    c.tap("space", 3)
    c.do("ticks 70")
    snap(c, "talk")


def tank(c):
    c.place(3, 142)
    use(c, "ACT_TANK")
    c.do("until scene == 2 90; until go_m == 0 90; ticks 12")

    def pour(times, side, n):                                 # so many materials further, then pour while he floats
        for _ in range(times):
            c.tap("c", 1)
            c.tick()
        c.hold("space", side)
        c.tick(n)
        c.hold()
    pour(0, "left", 40)
    pour(0, "right", 70)                                      # sand
    pour(1, "left", 45)                                       # water
    pour(1, "right", 40)                                      # seeds
    pour(1, "left", 25)                                       # lava
    film(c, "6tank", 60)
    c.hold("space", "right")
    c.tick(12)
    c.hold()
    snap(c, "tank")


def menu(c):
    c.do("poke spells 511; poke coins 320; " + "; ".join(f"poke bag[{i}] {i * 7 % 9 + 1}" for i in range(0, 34, 3)))
    sun(c, 900)
    c.place(0, 110)
    c.tap("tab", 3)
    c.do("ticks 14")
    snap(c, "menu")


def saves(c):
    sun(c, 1000)
    c.place(0, 110)
    c.do("poke day 9; poke level 7; poke autosave 1; key tab 3; ticks 12")
    for _ in range(4):
        c.tap("down")
        c.tick(4)
    c.do("key space 3; ticks 14; key space 3; ticks 14; key space 3; ticks 70; key down 2; ticks 4; key down 2; ticks 4")
    snap(c, "saves")


PICTURES = {f.__name__: f for f in (title, room, studio, kitchen, garden, storm, river, shop, magic, winter, die, talk, tank, menu, saves)}
PLAYED = {
    "runner": lambda n: played(n, lambda x: bots.runner(x, 0, 620), 3, "5runner", 60, 120),
    "bugs": lambda n: played(n, lambda x: bots.bugs(x, 0, 380), 1),
    "mine": lambda n: played(n, bots.mine, 3),
    "circuit": lambda n: played(n, lambda x: bots.circuit(x, 8), 1),
}


def take(name):
    if name in PLAYED:
        return PLAYED[name](name)
    c = Chip(name)
    c.shots = []
    PICTURES[name](c)
    shots = c.shots
    c.p.stdin.close()
    c.p.wait()
    for a in shots:
        subprocess.run([sys.executable, "sim/shot.py", *a])
    print("took", name, *c.log, sep="  ", flush=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--lang"]:
        lang, args = args[1], args[2:]
    os.makedirs(OUT, exist_ok=True)
    if subprocess.run(["bash", "sim/run.sh", "--lang", lang, "-c", "ticks 1"]).returncode:
        sys.exit(1)
    pids, todo, bad = {}, args or [*PLAYED, *PICTURES], 0
    while pids or todo:
        if not todo or len(pids) >= JOBS:
            pid, st = os.wait()
            n = pids.pop(pid)
            if st:
                bad += 1
                print("no picture of", n, flush=True)
            continue
        n = todo.pop(0)
        pid = os.fork()
        if not pid:
            signal.alarm(LIMIT)
            take(n)
            os._exit(0)
        pids[pid] = n
    parts = sorted(x for x in os.listdir(OUT) if x.startswith("part_") and x.endswith(".scr"))
    if parts:                                                 # one film of all scenes
        with open(f"{OUT}/clawd_os.gif.scr", "wb") as f:
            for x in parts:
                f.write(open(f"{OUT}/{x}", "rb").read())
                os.remove(f"{OUT}/{x}")
        subprocess.run([sys.executable, "sim/shot.py", "gif", f"{OUT}/clawd_os.gif", "3", "5"])
    sys.exit(bad > 0)
