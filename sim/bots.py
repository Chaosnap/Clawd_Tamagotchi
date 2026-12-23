#!/usr/bin/env python3
"""Players for the mini games: they see what a person sees (positions of things), press keys and must reach a goal.
   sim/remote.sh -g build/shots -- python3 sim/bots.py [--lang zh] [name ...]
Every bot plays on a simulated chip of its own; needs build/sim (sim/run.sh builds it)."""
import os
import subprocess
import sys
import time

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GO = "ticks 5; poke want_title 0; poke story 2048; connect; ticks 4; key left 2; ticks 12; key left 2; every 60"      # the first key only tells the chip that somebody is there
FLAGS, ATTR, X, Y, VX, VY, CONTACT, GFX, U0 = range(9)


class Chip:
    def __init__(self, name):
        self.p = subprocess.Popen(["build/sim/Vclawd_core", "-"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.name, self.shots, self.held, self.t, self.log = name, [], set(), time.time(), []
        self.fields = {}
        for line in open("build/sym.txt"):
            w = line.split()
            if w[0] == "v" and w[1] == "ENT":
                self.fields = {a.split(":")[0]: int(a.split(":")[1]) for a in w[5:]}
        self.do(GO)

    def do(self, cmds):
        out = []
        for c in cmds.split(";"):
            if not c.strip():
                continue
            self.p.stdin.write(c.strip() + "\n")
            while True:
                line = self.p.stdout.readline()
                if not line:
                    raise SystemExit(self.name + ": the simulator ended")
                if line == ".\n":
                    break
                out.append(line.rstrip("\n"))
        for x in out:
            if x.startswith("shot "):
                self.shots.append(x.split())
            elif "ERROR" in x:
                self.say(x)
        return out

    def peek(self, *names):
        v = [int(x.split("=")[1].split("(")[0]) for x in self.do("peek " + " ".join(names))]
        return v if len(v) > 1 else v[0]

    def dump(self, name, n):
        return [int(v) for x in self.do(f"dump {name} {n}") for v in x.split()]

    def things(self, first=40, last=64):
        """entities as dictionaries"""
        d = self.dump(f"ENT[{first}]", (last - first) * 16)
        out = []
        for i in range(last - first):
            w = d[i * 16:i * 16 + 16]
            e = {k: w[o] for k, o in self.fields.items()}
            e["n"], e["px"], e["py"] = first + i, e["x"] >> 5, e["y"] >> 5
            out.append(e)
        return out

    def hold(self, *keys):
        """exactly these keys are down from now on"""
        for k in self.held - set(keys):
            self.do("up " + k)
        for k in set(keys) - self.held:
            self.do("down " + k)
        self.held = set(keys)

    def tap(self, key, n=2):
        self.do(f"key {key} {n}")

    def tick(self, n=1):
        self.do(f"ticks {n}")

    def shot(self, name):
        self.do(f"shot build/shots/{name}.png 6")

    def place(self, m, x):
        self.do(f"poke go_x {x}; poke go_y 80; poke go_m {m + 1}; until go_m == 0 60; ticks 16")

    def say(self, s):
        self.log.append(s)

    def end(self, ok, what):
        self.do("check")
        self.p.stdin.close()
        self.p.wait()
        for a in self.shots:
            subprocess.run([sys.executable, "sim/shot.py", *a])
        print(f"{'PASS' if ok else 'FAILED'} {self.name}: {what} ({time.time() - self.t:.0f} s)", *self.log, sep="\n   ", flush=True)
        return ok


def cabinet(c, down):
    c.place(1, 132)
    c.tap("space", 3)
    c.do("until ui_by != 0 60; ticks 12")
    for _ in range(down):
        c.tap("down")
        c.tick(3)
    c.tap("space", 3)
    c.do("until scene == 2 60; until go_m == 0 60; ticks 2")
    if c.peek("scene") != 2:
        c.shot(c.name + "_lost")


def runner(name, goal=150, seconds=52):
    """Crab Runner: jump over what stands, duck under what flies"""
    c = Chip(name)
    cabinet(c, 0)
    org = c.peek("MAPTAB[12].base")
    t, pics, seen = 0, 0, set()
    while time.time() - c.t < seconds:
        hx, hy, hv, con = c.peek("ENT[8].x", "ENT[8].y", "ENT[8].vx", "ENT[8].contact")
        score, dead = c.peek("g_score", "r_dead")
        if dead or c.peek("scene") != 2:
            break
        x, y, ground = (hx & 0xFFFF) >> 5, hy >> 5, con & 1
        keys = set()
        row = c.dump(f"WORLD[{org + 640}]", 64)
        edge = next((i for i in range(1, 12) if not row[(x // 8 + i) % 64] & 0x4000), None)
        if edge is not None and (x // 8 + edge) * 8 - x <= 10 and ground:
            keys.add("up")
        for e in c.things():
            if not e["flags"] or e["u0"] not in (3, 4):
                continue
            dx = (e["px"] - x + 1024) % 512
            dx = dx - 512 if dx > 256 else dx
            rel = max(hv - e["vx"], 8) / 32
            when = dx / rel
            if e["py"] < 76:
                seen.add("bat")
                if -16 < dx < 34:
                    keys = {"down"}
            elif 0 < when < 13 and ground:
                seen.add(e["u0"])
                keys.add("up")
        if not ground and c.peek("ENT[8].vy") < 0:
            keys.add("up")
        c.hold(*keys)
        c.tick()
        t += 1
        if t % 110 == 60 and pics < 6:
            c.shot(f"{name}{pics}")
            pics += 1
    score, coins, speed = c.peek("g_score", "g_coins", "r_v")
    c.hold()
    if c.peek("r_dead"):
        c.tick(14)
        c.shot(f"{name}x")
    return c.end(score >= goal, f"{score} metres (goal {goal}), {coins} coins, speed {speed}, {t} ticks")


def bugs(name, goal=60, seconds=52, build=0):
    """Bug Hunt: guard the kernel, meet the nearest bug, swing"""
    c = Chip(name)
    cabinet(c, 1)
    if build:
        c.do(f"poke b_build {build}")
    t = pics = 0
    while time.time() - c.t < seconds:
        if c.peek("scene") != 2 or c.peek("b_life") <= 0:
            break
        hx, hy = c.peek("ENT[8].x", "ENT[8].y")
        x, y = hx >> 5, hy >> 5
        keys, best = set(), None
        for e in c.things(40, 48):
            if e["flags"] and (best is None or (e["py"] < 70, abs(e["px"] - 80)) < (best["py"] < 70, abs(best["px"] - 80))):
                best = e
        if best:
            d = best["px"] - x
            if best["py"] > 66 or abs(best["py"] - y) < 20:
                if abs(d) > 22:
                    keys.add("right" if d > 0 else "left")
                else:
                    keys.add("space" if t % 14 == 0 else "right" if d > 0 and c.peek("h_left") else "left" if d < 0 and not c.peek("h_left") else "none")
            else:
                stay = 104 if best["px"] > 80 else 56
                if abs(x - stay) > 5:
                    keys.add("right" if stay > x else "left")
        keys.discard("none")
        c.hold(*keys)
        c.tick()
        t += 1
        if t % 120 == 50 and pics < 5:
            c.shot(f"{name}{pics}")
            pics += 1
    c.hold()
    score, coins, life, build = c.peek("g_score", "g_coins", "b_life", "b_build")
    return c.end(score >= goal, f"{score} points (goal {goal}), {coins} coins, {life} lives, build {build}, {t} ticks")


BOTS = {
    "runner": runner, "runner_fast": lambda n: runner(n, 0), "bugs": bugs, "bugs_late": lambda n: bugs(n, 0, build=4),
}

if __name__ == "__main__":
    args = sys.argv[1:]
    lang = "zh"
    if args[:1] == ["--lang"]:
        lang, args = args[1], args[2:]
    os.makedirs("build/shots", exist_ok=True)
    if subprocess.run(["bash", "sim/run.sh", "--lang", lang, "-c", "ticks 1"]).returncode:
        sys.exit(1)
    pids = {}
    for n in args or list(BOTS):
        pid = os.fork()
        if not pid:
            os._exit(0 if BOTS[n](n) else 1)
        pids[pid] = n
    bad = 0
    while pids:
        pid, st = os.wait()
        bad += st != 0
        pids.pop(pid)
    sys.exit(bad > 0)
