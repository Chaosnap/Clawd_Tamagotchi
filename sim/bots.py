#!/usr/bin/env python3
"""Players for the mini games, the story, the menus and the board: they see what a person sees (positions of things), press keys and must reach a goal.
   sim/remote.sh -g build/shots -- python3 sim/bots.py [--lang zh] [name ...]
Every bot plays on a simulated chip of its own; needs build/sim (sim/run.sh builds it)."""
import os
import re
import signal
import subprocess
import sys
import time

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GO = "ticks 5; poke want_title 0; poke story 2048; connect; ticks 4; key left 2; ticks 12; key left 2; every 60"      # the first key only tells the chip that somebody is there
FLAGS, ATTR, X, Y, VX, VY, CONTACT, GFX, U0 = range(9)
VERBOSE = "VERBOSE" in os.environ
LIMIT, JOBS = int(os.environ.get("LIMIT", 170)), int(os.environ.get("JOBS", 8))      # seconds for one bot, bots at a time


class Chip:
    def __init__(self, name, go=GO):
        self.p = subprocess.Popen(["build/sim/Vclawd_core", "-"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.name, self.shots, self.held, self.t, self.log = name, [], set(), time.time(), []
        self.fields = {}
        for line in open("build/sym.txt"):
            w = line.split()
            if w[0] == "v" and w[1] == "ENT":
                self.fields = {a.split(":")[0]: int(a.split(":")[1]) for a in w[5:]}
        self.do(go)
        self.born = self.peek("SYS_TICK")

    def age(self):
        """ticks since the game began: limits must not depend on how busy the simulation host is"""
        return (self.peek("SYS_TICK") - self.born) & 0xFFFF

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
                self.shots.append(tuple(x.split()))
            elif "ERROR" in x:
                self.say(x)
        return out

    def peek(self, *names):
        v = [int(x.split("=")[1].split("(")[0]) for x in self.do("peek " + " ".join(names))]
        return v if len(v) > 1 else v[0]

    def const(self, name):
        return next(int(x.split()[2]) for x in open("build/sym.txt") if x.startswith(f"c {name} "))

    def dump(self, name, n):
        return [int(v) for x in self.do(f"dump {name} {n}") for v in re.findall(r"-?\d+", x)]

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
        for a in dict.fromkeys(self.shots):
            subprocess.run([sys.executable, "sim/shot.py", *a])
        print(f"{'PASS' if ok else 'FAILED'} {self.name}: {what} ({time.time() - self.t:.0f} s)", *self.log, sep="\n   ", flush=True)
        return ok


def use(c, what, keys=3):
    """he stands there already; a neighbour who is nearer would be talked to instead, so wait until nobody is in the way"""
    c.do(f"until near == {what} 400")
    c.tap("space", keys)


def cabinet(c, down):
    c.place(1, 132)
    use(c, "ACT_ARCADE")
    c.do("until ui_by != 0 60; ticks 12")
    for _ in range(down):
        c.tap("down")
        c.tick(3)
    c.tap("space", 3)
    c.do("until scene == 2 60; until go_m == 0 60; ticks 2")
    if c.peek("scene") != 2:
        c.shot(c.name + "_lost")


def runner(name, goal=150, ticks=700):
    """Crab Runner: jump over what stands, duck under what flies"""
    c = Chip(name)
    cabinet(c, 0)
    org = c.peek("MAPTAB[12].base")
    t, pics, seen = 0, 0, set()
    while c.age() < ticks:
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


def bugs(name, goal=30, ticks=1100, build=0):
    """Bug Hunt: stand on the side from which the next bug comes, strike when it is in reach"""
    c = Chip(name)
    cabinet(c, 1)
    if build:
        c.do(f"poke b_build {build}")
    t = pics = cool = 0
    while c.age() < ticks:
        if c.peek("scene") != 2 or c.peek("b_life") <= 0:
            break
        hx, hy, left = c.peek("ENT[8].x", "ENT[8].y", "h_left")
        x, y = hx >> 5, hy >> 5
        cool -= cool > 0
        keys = set()
        near = [e for e in c.things(40, 48) if e["flags"]]
        low = sorted((e for e in near if e["py"] > 58), key=lambda e: abs(e["px"] - 80))
        if low:
            d = low[0]["px"] - x
            ahead = -d if left else d
            if -6 < ahead < 27 and abs(low[0]["py"] - y) < 20:
                if not cool:
                    keys, cool = {"space"}, 13
            else:
                keys.add("right" if d > 0 else "left")
        elif near:                                            # not down yet: wait on that side of the kernel
            e = max(near, key=lambda e: e["py"])
            stay = 100 if e["px"] > 80 else 60
            if abs(x - stay) > 4:
                keys.add("right" if stay > x else "left")
        c.hold(*keys)
        c.tick()
        t += 1
        if t % 150 == 50 and pics < 5:
            c.shot(f"{name}{pics}")
            pics += 1
    c.hold()
    score, coins, life, build = c.peek("g_score", "g_coins", "b_life", "b_build")
    return c.end(score >= goal, f"{score} points (goal {goal}), {coins} coins, {life} lives, build {build}, {t} ticks")


def circuit(name, level=0, boards=1, ticks=3000):
    """Circuit Puzzle: solve the board, then turn the pieces with the cursor"""
    sys.path.insert(0, "tools")
    from wires import AND, LAMP, N, SWITCH, WIRE, solve, turn
    c = Chip(name)
    c.do(f"poke best[4] {level}")
    c.place(3, 122)
    use(c, "ACT_PUZZLE")
    c.do("until scene == 2 90; until go_m == 0 90; ticks 14")
    x, y, done, moves = 5, 3, 0, 0
    while done < boards and c.age() < ticks:
        cells = c.dump("TEXT[1320]", N)
        kind = [v >> 4 & 7 for v in cells]
        arms, ways = solve(cells)
        if not ways:
            return c.end(False, f"board {level + done + 1} has no solution")
        todo = {i: min(n for n in range(4) if turn(cells[i] & 15, n) == arms[i]) if kind[i] in (WIRE, LAMP) else int(kind[i] == SWITCH and (i in ways[0]) != bool(cells[i] & 0x80)) for i in range(N) if kind[i] < AND}
        todo = {i: n for i, n in todo.items() if n}
        if done == 0:
            c.shot(name + "0")
        while todo:
            i = min(todo, key=lambda i: abs(i % 11 - x) + abs(i // 11 - y))
            while (x, y) != (i % 11, i // 11):
                c.tap("right" if i % 11 > x else "left" if i % 11 < x else "down" if i // 11 > y else "up", 1)
                x, y = x + (i % 11 > x) - (i % 11 < x), y + (i % 11 == x) * ((i // 11 > y) - (i // 11 < y))
                c.tick()
                moves += 1
            for _ in range(todo.pop(i)):
                c.tap("space", 1)
                c.tick()
                moves += 1
        c.do(f"until g_score == {done + 1} 60; ticks 10")
        c.shot(f"{name}{done + 1}")
        if c.peek("g_score") != done + 1:
            break
        done += 1
        c.tick(40)
    c.tap("x")
    c.do("until scene == 1 60; ticks 16")
    c.shot(name + "_home")
    return c.end(done == boards and c.peek("best[4]") == level + boards, f"{done} of {boards} boards from level {level + 1} on, {moves} keys, {c.peek('coins')} coins")


def tank(name, lab=0, ticks=1800):
    """Particle Sandbox: carry out one of the four experiments"""
    c = Chip(name)
    c.do(f"poke labs {lab}")
    c.place(3, 142)
    use(c, "ACT_TANK")
    c.do("until scene == 2 90; until go_m == 0 90; ticks 12")
    have, t = 0, 0

    def take(m):
        nonlocal have
        while have != m:
            c.tap("c", 1)
            c.tick()
            have = (have + 1) % 13

    def pour(m, n, *keys):
        nonlocal t
        take(m)
        c.hold("space", *keys)
        for _ in range(n):
            if c.peek("labs") != lab or c.age() > ticks:
                break
            c.tick()
            t += 1
        c.hold()
    SAND, WATER, SEEDS, LAVA, FIRE, OIL, POWDER, ACID, ICE, WOOD = range(10)
    pour(SAND, 30, "left")
    pour(SAND, 60, "right")
    best, first = 0, c.peek("labs")
    while c.peek("labs") == first and c.age() < ticks:
        side = "left" if (c.peek("ENT[8].x") & 0xFFFF) >> 5 > 80 else "right"
        if lab % 4 == 0:
            pour(SEEDS, 40, side)
            pour(WATER, 90, "right" if side == "left" else "left")
        elif lab % 4 == 1:
            pour(WATER, 60, side)
            pour(LAVA, 60, "right" if side == "left" else "left")
        elif lab % 4 == 2:
            pour(POWDER, 70, side)
            pour(FIRE, 6)
        else:
            pour(OIL, 60, side)
            pour(FIRE, 5)
        for _ in range(40):
            c.tick()
            t += 1
            best = max(best, c.peek("CACOUNT"))
            if c.peek("labs") != first:
                break
        c.shot(f"{name}{min(t // 150, 9)}")
    ok = c.peek("labs") == first + 1
    c.tick(6)
    c.shot(name + "_end")
    c.tap("x")
    c.do("until scene == 1 60; ticks 30")
    c.shot(name + "_home")
    return c.end(ok, f"experiment {lab + 1} after {t} ticks, most cells {best}, {c.peek('coins')} coins")


def fishing(name, ticks=2200, slow=1):
    """Fishing: stop the bar in the gold, answer the bite, keep the line from breaking. slow: looks at the bar only every so many ticks"""
    c = Chip(name)
    c.place(7, 158)
    use(c, "ACT_FISH", 2)
    before = c.dump("bag[0]", 40)
    throws = 0
    while c.age() < ticks:
        if not c.peek("h_act"):                               # nothing happens any more: try again
            now = c.dump("bag[0]", 40)
            if now != before:
                break
            c.tap("space", 2)
            c.tick(4)
        elif c.peek("WIN[5].ctl") and c.peek("ui_by"):        # the bar for the throw: cell 31 is the middle of the gold
            row = c.dump("TEXT[1932]", 44)
            x = next((k for k, v in enumerate(row) if v >> 12 & 15 == 8), 0)
            if 29 <= x <= 33:
                c.tap("space", 1)
                throws += 1
                c.tick(20)
                if throws == 1:
                    c.shot(name + "_wait")
            c.tick()
        elif c.peek("WIN[5].ctl"):                            # reeling in
            row = c.dump("TEXT[1932]", 44)
            full = sum(v >> 12 & 15 in (2, 3) for v in row)
            c.hold(*(["space"] if full < 22 else []))
            c.tick(slow)
            if full == 20:
                c.shot(name + "_reel")
        elif c.peek("h_eyes") == 3:                           # wide eyes: a bite
            c.hold("space")                                   # and does not let go, as anybody would
            c.shot(name + "_bite")
            c.tick(slow)
        else:
            c.hold()
            c.tick(2)
    c.hold()
    now = c.dump("bag[0]", 40)
    got = {i: b - a for i, (a, b) in enumerate(zip(before, now)) if b != a}
    c.shot(name + "_end")
    return c.end(bool(got), f"things caught {got}, best {c.peek('best[2]')} cm, {throws} throws")


def mine(name):
    """Silicon Miner: dig down and to the right, take the ladder to the next level, come back up with the ores"""
    c = Chip(name)
    c.place(6, 588)
    before = c.dump("bag[0]", 40)
    use(c, "ACT_MINE")
    c.do("until scene == 2 200; until go_m == 0 90; ticks 16")
    c.shot(name + "0")
    org, ore = c.peek("MAPTAB[8].base"), c.const("T_ORE") & 1023
    still, was = 0, (0, 0)
    for t in range(360):                                      # towards the nearest ore that lies at his height, else down
        if t % 4 == 0:
            x, y = c.peek("ENT[8].x") >> 5, c.peek("ENT[8].y") >> 5
            row = (y - 4) >> 3
            line = [c.dump(f"WORLD[{org + r * 64}]", 64) for r in (row, row - 1)]
            seen = [k * 8 + 4 - x for r in line for k, v in enumerate(r) if ore <= v & 1023 < ore + 6]
            seen = [d for d in seen if abs(d) < 60]
            way = "down" if not seen else "right" if min(seen, key=abs) > 0 else "left"
            still = still + 1 if (x, y) == was else 0         # bedrock: walk on
            was = x, y
            if way == "down" and still % 16 > 6:
                way = "right"
            if y > 300:
                way = "up"
        c.hold("space", way)
        c.tick()
        if t % 120 == 80:
            c.shot(f"{name}{t // 120 + 1}")
    c.hold()
    ores, deep = c.peek("g_score"), c.peek("ENT[8].y") >> 5
    c.do(f"poke ENT[8].x {392 << 5}; poke ENT[8].y {327 << 5}; poke ENT[8].vx 0; ticks 20")      # (the way through all that rock is long)
    c.shot(name + "_ladder")
    c.hold("right")
    for _ in range(60):
        c.tick()
        if c.peek("ENT[8].x") >> 5 >= 411:
            break
    c.hold("down")
    c.do("until m_lv == 2 60; until go_m != 0 90; until go_m == 0 90; ticks 16")
    c.hold()
    c.shot(name + "_level2")
    level = c.peek("m_lv")
    c.hold("left")
    for _ in range(60):
        c.tick()
        if c.peek("ENT[8].x") >> 5 <= 45:
            break
    c.hold("up")
    c.do("until scene == 1 150; ticks 12")
    c.hold()
    c.do("until h_act == 0 200; ticks 10")
    c.shot(name + "_home")
    now = c.dump("bag[0]", 40)
    got = {i: b - a for i, (a, b) in enumerate(zip(before, now)) if b != a}
    return c.end(level == 2 and ores > 0 and sum(got.values()) == ores and c.peek("scene") == 1, f"{ores} ores at {deep}, level {level}, brought home {got}")


def says(name, goal=4):
    """Crab Says needs no terminal: hold the two middle buttons, watch the four coloured lamps, repeat the row, then make a mistake"""
    c = Chip(name)

    def lit():
        return {i for i in range(4) if c.peek(f"RGB[{i}].mode") & 15 == 1}
    c.do("poke idle 9999; ticks 6; btndown 1; btndown 2; ticks 30; btnup 1; btnup 2; until LED_MASTER == 160 20")
    seen = set()
    while len(seen) < 4 or lit():                             # all four say hello
        seen |= lit()
        c.tick(2)
    done = 0
    while done < goal:
        row, was = [], set()
        while len(row) <= done:
            now = lit()
            row += sorted(now - was)
            was = now
            c.tick()
        if done == goal - 1:
            c.shot(name + "0")
        c.do(f"until RGB[{row[-1]}].mode == 0 30")
        for k in row:
            c.do(f"btndown {k}; until RGB[{k}].mode == 1 4; ticks 2; btnup {k}; until RGB[{k}].mode == 0 9")     # the lamp follows the finger
        done += 1
    c.do("ticks 90; btn 3 3; btn 2 3; btn 1 3")
    joy = 0
    for _ in range(30):                                       # the presses of the game must not stroke or feed him afterwards
        c.tick(2)
        joy = max(joy, c.peek("joy"))
    best = c.peek("best[5]")
    c.shot(name + "_end")
    return c.end(best == goal and not joy, f"{best} in a row, {c.peek('coins')} coins" + ", buttons went on working as orders" * bool(joy))


# ---------------------------------------------------------------- what happens by itself, and the story
def bits(words):
    return {16 * i + k for i, w in enumerate(words) for k in range(16) if w >> k & 1}


def event(name, m, x, minute, dice, got, setup="", touch=False, last=60):
    """The dice are loaded, the hour strikes, he touches what has come; `got` names what he has to have afterwards: a thing, clothes, a bit of the story"""
    c = Chip(name)
    c.place(m, x)
    if setup:
        c.do(setup)

    def have():
        return {"bag": c.dump("bag[0]", 40), "fit": bits(c.dump("closet[0]", 3)), "story": bits([c.peek("story")]), "notes": c.peek("note_in")}
    before = have()
    c.do(f"poke dice {dice + 1}; poke minute {minute}; " + ("until ENT[37].flags != 0 60" if got[0] != "notes" else "ticks 40"))
    c.tick(40)
    c.shot(name)
    if touch:
        c.do(f"until ENT[37].y >= {79 << 5} 200; ticks 4")
        c.do(f"poke ENT[8].x {c.peek('ENT[37].x')}")
    c.do(f"until ENT[37].flags == 0 {last}; ticks 8")
    c.shot(name + "_end")
    now = have()
    kind, what = got
    if kind == "bag":
        what = c.const(what)
        ok = now["bag"][what] > before["bag"][what]
    elif kind == "notes":
        ok = now["notes"] > before["notes"]
    else:
        new = now[kind] - before[kind]
        ok = c.const(what) in new if isinstance(what, str) else what in new if what is not None else bool(new)
    return c.end(ok, f"new: notes {now['notes'] - before['notes']}, clothes {sorted(now['fit'] - before['fit'])}, story {sorted(now['story'] - before['story'])}, "
                 f"things {[i for i in range(40) if now['bag'][i] > before['bag'][i]]}")


def thunder(name):
    c = Chip(name)
    c.place(5, 200)
    c.do("; ".join(f"poke air[{i}] 511" for i in range(32)))
    c.do("poke cloud 255; until rain > 2 60; poke dice 13; until storm > 0 60; ticks 3")
    c.shot(name)
    ok = c.peek("RGB[0].mode") & 15 != 0
    c.do("poke dice 0; until storm == 0 400")
    return c.end(ok, "it has thundered")


def chat(c, answers, pages=60):
    """a dialogue: A turns the page, a list gets the next answer; done when no panel comes any more"""
    quiet = 0
    for _ in range(pages):
        c.tick(4)
        ui, bar = c.peek("ui_by", "ENT[63].flags")
        quiet = 0 if ui else quiet + 1
        if quiet > 8:
            return
        if ui:
            if bar:
                k = answers.pop(0)
                for _ in range(k() if callable(k) else k):
                    c.tap("down")
            c.tap("space")


def owl(name):
    """Three riddles by night"""
    c = Chip(name)
    c.place(6, 456)
    c.do("poke minute 1320; ticks 34; until near != 0 200")
    n = c.peek("bag[IT_FRAGMENT]")
    c.tap("space", 3)
    right = [0, 1, 2, 0, 2, 0]                                # the third column of RIDDLES
    chat(c, [3] + [lambda: right[c.peek("r_row") // 5]] * 3)
    c.shot(name)
    return c.end(c.peek("bag[IT_FRAGMENT]") == n + 1, "a fragment from the owl")


def door(name):
    """The round door, The Die, the Oracle, the bench on which the laws of nature are changed"""
    c = Chip(name)
    c.place(3, 28)
    c.do("poke bag[IT_FRAGMENT] 4")
    use(c, "ACT_ROUND")
    c.do("ticks 90")
    c.shot(name + "0")
    c.do("until h_map == 10 200; until go_m == 0 60; ticks 16")
    c.shot(name + "1")
    c.place(10, 244)
    c.do("until near != 0 200")
    c.tap("space", 3)
    chat(c, [2])
    c.shot(name + "2")
    end = c.const("ST_ORACLE") in bits([c.peek("story")])
    c.do("poke go_x 288; poke go_y 56; poke go_m 11; until go_m == 0 60; ticks 16")
    use(c, "ACT_LAWS")
    c.do("until ui_by != 0 60; ticks 8")
    c.shot(name + "3")
    c.tap("space")
    c.do("ticks 4")
    grav = c.peek("SYS_GRAV")
    c.tap("x")
    return c.end(end and grav == 3, f"story {sorted(bits([c.peek('story')]))}, gravity {grav}")


def spots():
    """every place where he can do something, from the table in game/clawd/hero.pin: (activity, map, x)"""
    text = open("game/clawd/hero.pin", encoding="utf-8").read()
    text = text[text.index("table SPOTS"):]
    names = {w[1]: int(w[2]) for w in map(str.split, open("build/sym.txt")) if w[0] == "c"}
    return [(a, names[m], eval(x, {}, names)) for m, x, a in re.findall(r"AT\((\w+), ([^)]*)\), (\w+)", text[:text.index("};")])]


def hour_for(a):
    return 1320 if a in ("ACT_OWL", "ACT_SLEEP") else 540 if a == "ACT_TALK" else 660


def reach(c, a, m, x):
    """stands where this can be done, or says no. Berries grow on other bushes every day, and at night the owl himself sits in his tree"""
    want = {"ACT_TALK": ["OTTO"], "ACT_OWL": ["HOOT"]}.get(a, [])
    want = [64 + c.const(n) for n in want] + [c.const(a)]
    for x in (40, 264, 496, 680) if a == "ACT_GATHER" else (x,):
        c.place(m, x)
        for _ in range(4 if a == "ACT_GATHER" else 40):       # somebody else may stand there first
            if c.peek("near") in want:
                return True
            c.tick(10)
    return False


def hand(name, part, parts=8):
    """somebody presses space at every place, plays with it like a child, and must be able to walk away afterwards"""
    c = Chip(name)
    bad, took = [], []
    for a, m, x in spots()[part::parts]:
        c.do(f"poke minute {hour_for(a)}; poke bag[IT_FRAGMENT] 4; poke coins 200; poke food 600; poke rest 700")
        if not reach(c, a, m, x):
            bad.append(f"{a}: he does not get there, near is {c.peek('near')}")
            continue
        c.tap("space", 3)
        calm = n = game = 0
        while calm < 4 and n < 150:
            c.tick(8)
            n += 1
            scene, ui, act, travel = c.peek("scene", "ui_by", "h_act", "go_m")
            calm = 0 if scene != 1 or ui or act or travel else calm + 1
            game = game + 1 if scene == 2 else 0
            if game > 4 or scene == 1 and (ui and n > 10 or act and n > 60):
                c.tap("x", 3)                                 # enough of it
            elif scene == 1 and ui:
                c.tap("space", 3)
        x0, m0 = c.peek("ENT[8].x", "h_map")
        c.hold("left" if (x0 & 0xFFFF) >> 5 > 40 else "right")
        c.tick(16)
        c.hold()
        x1, m1 = c.peek("ENT[8].x", "h_map")
        took.append(n * 8)
        if VERBOSE:
            print(f"  {name} {a}: {n * 8} ticks, then {(x1 - x0) / 32:.0f} pixels ({time.time() - c.t:.0f} s)", flush=True)
        if calm < 4 or abs(x1 - x0) < 200 and m1 == m0:
            bad.append(f"{a}: scene, panel, activity {c.peek('scene', 'ui_by', 'h_act')} after {n * 8} ticks, then walked {(x1 - x0) / 32:.0f} pixels")
            c.shot(f"{name}_{a}")
        c.do("ticks 4; until go_m == 0 60")
    return c.end(not bad, "; ".join(bad) or f"{len(took)} places, at most {max(took)} ticks")


def alone(name, part, parts=12):
    """the same places when nobody plays: he feels like it, goes there, does it and comes to an end"""
    c = Chip(name)
    bad, took = [], []
    for a, m, x in spots()[part::parts]:
        if a in ("ACT_ROUND", "ACT_DOOR", "ACT_BOAT"):        # he never does that on his own
            continue
        k = c.const(a)
        c.do(f"key left 2; ticks 8; poke minute {hour_for(a)}; poke food {200 if a in ('ACT_EAT', 'ACT_FRIDGE') else 600}; poke rest {100 if a == 'ACT_SLEEP' else 700}; poke bag[IT_SOUP] 2")
        c.place(m, x + 24 if x < 80 else x - 24)
        c.do(f"poke love[{k}] 3000; poke idle 9999")
        t, other = 0, set()
        while (act := c.peek("h_act")) != k and t < 900:
            other.add(act)
            c.do(f"poke idle 9999; poke love[{k}] 3000; ticks 6")
            t += 6
        n = 0
        while c.peek("h_act") == k and n < 1600:
            c.do("ticks 10; poke warp 1" if a == "ACT_SLEEP" else "ticks 10")      # a night in a quarter of a minute
            n += 10
        took.append((n, a))
        if VERBOSE:
            print(f"  {name} {a}: began after {t}, took {n} ticks ({time.time() - c.t:.0f} s)", flush=True)
        for _ in range(60):                                   # afterwards he may have a word with a neighbour, but that ends, too
            ui, y, cy = c.peek("ui_by", "ENT[8].y", "scene")
            if not ui:
                break
            c.tick(10)
        if t >= 900 or n >= 1600 or ui or cy != 1 or not 0 < y >> 5 < 124:
            bad.append(f"{a}: began after {t} (did {sorted(other)}), took {n} ticks, panel {ui}, scene {cy}, y {y >> 5}")
            c.shot(f"{name}_{a}")
    return c.end(not bad, "; ".join(bad) or f"{len(took)} activities, the longest {max(took)}")


def free(c):
    """whatever he does: enough of it, he waits for orders again"""
    c.do("key left 2; ticks 4")
    for _ in range(90):
        if c.peek("scene", "ui_by", "h_act", "go_m") == [1, 0, 0, 0]:
            return True
        c.tap("x", 3)
        c.tick(6)
    return False


def asked(c):
    """until a page waits for an answer or a game has begun, but not for ever"""
    c.tick(12)
    for _ in range(14):
        scene, ui = c.peek("scene", "ui_by")
        if ui or scene == 2:
            break
        c.tick(10)
    c.tick(12)


def leave(name, part, parts=14):
    """somebody begins something and goes away in the middle of it: no page, no bar and no game may wait for ever, he has a life of his own"""
    c = Chip(name)
    bad, took = [], []
    for a, m, x in (spots() + [("ACT_TALK", c.const("M_RIVER"), 122)] + [(f"menu {k}", 0, 84) for k in range(7)])[part::parts]:      # Otto stands on the pier all morning
        own = -1 if a.startswith("menu") else c.const(a)
        for deep in range(2 if a == "ACT_PUZZLE" else 4):     # so many pages are answered first (a puzzle has only one, and is slow to simulate)
            if not free(c):
                bad.append(f"{a}: he is not free before page {deep}")
                break
            c.do(f"poke minute {hour_for(a)}; poke coins 200; poke food 600; poke rest 700; " + "; ".join(f"poke bag[IT_{i}] 5" for i in ("FRAGMENT", "EGG", "WHEAT", "COPPER")))
            if own < 0:
                c.place(m, x)
                c.do("key tab 3; until ui_by != 0 60; ticks 8" + "; key down 2; ticks 3" * int(a[5:]))
            elif not reach(c, a, m, x):
                bad.append(f"{a}: he does not get there, near is {c.peek('near')}")
                break
            c.tap("space", 3)
            for _ in range(deep):
                asked(c)
                c.tap("space", 3)
            asked(c)
            scene, ui, act = c.peek("scene", "ui_by", "h_act")
            if scene == 1 and not ui and (deep or act != own):
                break                                         # nothing that waits for an answer
            c.do("poke idle 1195")
            n = 0
            while n < 1700:
                c.do("ticks 10; poke warp 1" if a == "ACT_SLEEP" else "ticks 10")
                n += 10
                scene, ui, act = c.peek("scene", "ui_by", "h_act")
                if scene == 1 and not ui and act != own:
                    break
            else:
                bad.append(f"{a}, page {deep}: scene, panel, activity {(scene, ui, act)} after {n} ticks without anybody")
                c.shot(f"{name}_{a.replace(' ', '')}_{deep}")
            took.append((n, a, deep))
            if VERBOSE:
                print(f"  {name} {a} page {deep}: {n} ticks ({time.time() - c.t:.0f} s)", flush=True)
    return c.end(not bad, "; ".join(bad) or f"{len(took)} times left alone, at most {max(took)}")


def walk(c, m, x=None):
    """by hand to another map: lab, studio, room, kitchen, garden, forest and river lie in a row"""
    row = [3, 1, 0, 2, 5, 6, 7]
    for _ in range(9):
        here = c.peek("h_map")
        if here == m or here not in row:
            break
        right = row.index(m) > row.index(here)
        if here == 5 and not right:                           # the door of the house
            stand_at(c, 72)
            c.do("until near == ACT_DOOR 60")
            c.tap("space", 3)
            c.tick(20)
        else:
            c.hold("right" if right else "left")
            for _ in range(160):
                c.tick(4)
                if c.peek("h_map") != here:
                    break
            c.hold()
        c.do("until go_m == 0 60; ticks 6")
    if c.peek("h_map") != m:
        c.say(f"cannot get to map {m}, he is on {c.peek('h_map')}")
    if x is not None:
        stand_at(c, x)


def stand_at(c, x):
    for _ in range(300):
        d = x - ((c.peek("ENT[8].x") & 0xFFFF) >> 5)
        if abs(d) < 4:
            break
        c.hold("right" if d > 0 else "left")
        c.tick(2 if abs(d) > 24 else 1)
    c.hold()
    c.tick(4)


def first_day(name, part):
    """from power-on and with nothing but keys, as somebody plays who has never seen it"""
    c = Chip(name, "ticks 30; connect; ticks 30; every 60")
    c.do("until scene == SC_TITLE 90; key enter 2; ticks 100; assert scene == SC_TITLE")
    c.shot(name + "_title")
    c.do("key enter 2; until scene == SC_LIFE 60; until ui_by != 0 200")          # "Go on"; he sees that somebody is there
    c.shot(name + "_hello")
    chat(c, [])
    c.do("assert manual == 1; assert ui_by == 0")
    if part == 0:                                             # to the left: code, coffee, the arcade, the lab
        walk(c, 1, c.const("S_STUDIO_DESK_X"))
        c.do("until near == ACT_CODE 60; key space 3; ticks 40; assert h_act == ACT_CODE; key x 3; ticks 20; assert h_act == 0")
        stand_at(c, c.const("S_STUDIO_CABINET_X"))
        c.do("until near == ACT_ARCADE 60; key space 3; until ui_by != 0 60; ticks 12; key space 3; until scene == 2 60; until go_m == 0 60; ticks 30; key up 4; ticks 20")
        c.shot(name + "_arcade")
        c.do("key x 3; ticks 10")
        for _ in range(12):
            if c.peek("scene") == 1 and not c.peek("ui_by"):
                break
            c.do("key x 3; ticks 14")
        c.do("assert scene == SC_LIFE; until go_m == 0 60; assert h_map == 1")
        walk(c, 3, c.const("S_LAB_BENCH_X"))
        c.do("assert h_map == 3")
        walk(c, 0)
    else:                                                     # to the right: something to eat, the garden, the forest, the shop
        walk(c, 2, c.const("S_KITCHEN_FRIDGE_X"))
        c.do("until near == ACT_FRIDGE 60; key space 3; ticks 60")
        chat(c, [0, 0, 0, 0])
        walk(c, 5, c.const("S_GARDEN_MAILBOX_X"))
        c.do("assert h_map == 5; until near == ACT_MAIL 60; key space 3; ticks 40")
        chat(c, [0, 0, 0])
        c.do("until h_act == 0 300")
        walk(c, 2)
        c.do("assert h_map == 2")
        walk(c, 6, c.const("S_FOREST_SHOPDOOR_X"))
        c.do("assert h_map == 6; until near == ACT_DOOR 100; key space 3; until h_map == 4 60; until go_m == 0 60")
    c.shot(name + "_end")
    return c.end(not c.log, "; ".join(c.log) or "the day is over")


TOUR = ((0, 25, "left", 1), (1, 25, "left", 3), (3, 135, "right", 1), (1, 135, "right", 0), (0, 135, "right", 2), (2, 25, "left", 0), (2, 135, "right", 5), (5, 424, "right", 6),
        (6, 25, "left", 5), (6, 744, "right", 7), (7, 25, "left", 6), (4, 25, "left", 6), (9, 25, "left", 7), (10, 30, "left", 3), (5, 72, "", 2), (6, 216, "", 4))      # from, start, key, to


def tour(name, part):
    """by hand, with the arrow keys only, through every door that stands open, in both directions, and through the others with the space bar"""
    c = Chip(name)
    bad = []
    for m, x, key, to in TOUR[part::4]:
        c.place(m, x)
        if not key:
            c.do("until near != 0 60")
            c.tap("space", 3)
            c.do("ticks 40; until go_m == 0 60; ticks 12")
            if c.peek("h_map") != to:
                bad.append(f"door from {m} to {to}")
            continue
        c.hold(key)
        for t in range(0, 60, 4):
            c.tick(4)
            if c.peek("h_map") != m:
                break
        c.hold()
        c.do("until go_m == 0 60; ticks 12")
        if c.peek("h_map") != to:
            bad.append(f"{m} to {to}: on map {c.peek('h_map')} at {(c.peek('ENT[8].x') & 0xFFFF) >> 5} after {t} ticks")
    return c.end(not bad, f"{len(TOUR[part::4])} doors" if not bad else "; ".join(bad))


EVENTS = {
    "parcel": (5, 200, 599, 0, ("bag", "IT_LETTER"), "", True), "birthday": (0, 60, 599, 11, ("fit", 15), "poke day 12", True), "present": (0, 60, 599, 11, ("fit", None), "poke day 16", True),
    "ufo": (5, 200, 1379, 2, ("fit", 34), "", False, 320), "whale": (7, 200, 599, 3, ("story", "ST_WHALE"), "", False, 460), "visitor": (5, 150, 599, 5, ("bag", "IT_SHELL"), "", False, 560),
    "radio": (0, 60, 1379, 7, ("notes", 1), "poke gadgets 8"),
}
# ---------------------------------------------------------------- short scenes: commands of the simulator (docs/spec/SIMULATION.md) that must all succeed
def go(m, x):
    return f"poke go_x {x}; poke go_y 80; poke go_m {m + 1}; until go_m == 0 60; ticks 16; "


DOWN, YES = "key down 2; ticks 4; ", "key up 2; ticks 4; key space 3; "      # a question starts on "no"
SAVES = "key tab 3; ticks 12; " + DOWN * 4 + "key space 3; ticks 14; "       # the page with the saved games, first place
SCENES = {
    # the board: switch 0 lets the buttons steer him, otherwise they stroke, feed, light and call him; two outer ones save
    "steer": go(0, 84) + "sw 0 1; ticks 4; btn 3 12; assert ENT[8].x < 2600; btn 2 30; assert ENT[8].x > 2688; btn 0 3; ticks 12; assert ENT[8].vy < 200",
    "alone": "poke idle 9999; ticks 6; assert manual == 0; poke food 300; poke lamp 0; poke joy 0; btn 0 3; ticks 2; assert joy > 0; ticks 30; btn 1 3; ticks 6; assert food > 300; ticks 30; "
             "btn 2 3; ticks 6; assert lamp == 1; until h_et == 0 90; btn 3 3; until h_et > 0 60; until order == 0 60; poke food 100; poke rest 300; ticks 12; assert MLED[1].mode > 0; assert MLED[2].mode > 0; btn 2 30; ticks 4; assert theme == 1; "
             "sw 0 1; ticks 3; btn 2 30; ticks 3; assert theme == 1",
    "two_buttons": "poke coins 777; poke day 5; btndown 0; btndown 3; ticks 95; btnup 0; btnup 3; until saving == 0 400; ticks 10; poke coins 5; reset; ticks 10; assert coins == 777; assert day == 5; ticks 60",
    # the menu: save, load, delete; a new world leaves the saved ones alone; the night saves by itself
    "save_load": "poke coins 777; poke day 9; " + SAVES + "key space 3; ticks 14; key space 3; ticks 60; assert half[0].seq > 0; poke coins 5; key space 3; ticks 12; " + DOWN + "key space 3; ticks 15; " + YES
                 + "ticks 90; assert coins == 777; assert day == 9",
    "delete": SAVES + "key space 3; ticks 14; key space 3; ticks 60; assert half[0].seq > 0; key space 3; ticks 12; " + DOWN * 2 + "key space 3; ticks 15; " + YES
              + "ticks 6; until saving == 0 400; ticks 6; assert half[0].seq == 0; assert half[1].seq == 0; reset; ticks 10; assert half[0].seq == 0; ticks 40",
    "say_no": SAVES + "key space 3; ticks 14; key space 3; ticks 60; key space 3; ticks 12; " + DOWN * 2 + "key space 3; ticks 15; key space 3; ticks 60; assert half[0].seq > 0",
    "new_world": "poke coins 777; poke day 9; poke want_title 1; ticks 110; " + DOWN + "key enter 2; ticks 20; " + YES + "ticks 70; assert day == 1; assert coins == 60; ticks 60",
    "nights": "poke autosave 1; poke coins 432; poke minute 1438; until half[6].seq > 0 200; until saving == 0 200; poke coins 5; reset; ticks 10; assert coins == 432; ticks 40",
    # the settings: colours, time, lamps, terminals without a colour table
    "settings": "key tab 3; ticks 12; " + DOWN * 5 + "key space 3; ticks 14; key space 2; ticks 8; assert theme == 1; check; " + DOWN + "key space 2; ticks 4; assert fast == 1; " + DOWN + "key space 2; ticks 4; assert glow == 3; "
                + DOWN + "every 1; key space 2; ticks 12; assert SYS_CTRL == 5; check; key x 2; ticks 12; key x 2; ticks 20; key right 20; check; every 60",
    # furniture: put down, picked up (there is room for three of a kind), used
    "furniture": go(0, 84) + "poke attic 3; key tab 3; ticks 12; " + DOWN * 3 + "key space 3; ticks 14; key space 3; ticks 8; " + "key up 2; ticks 4; " * 2
                 + "key space 3; ticks 6; assert attic == 2; assert home[0] > 0; poke attic 7; key space 3; ticks 6; assert attic == 7; assert home[0] > 0; "
                   "poke attic 6; key space 3; ticks 6; assert attic == 7; assert home[0] == 0; key space 3; ticks 6; assert attic == 6; assert home[0] > 0; key x 3; until ui_by == 0 60; "
                   "shot build/shots/furniture1.png 6; until near == ACT_FURN 60; key space 3; ticks 6; assert h_act == ACT_FURN; until h_act == 0 260",
    # gadgets and clothes that do something, the mouse
    "glide": go(7, 50) + "down up; ticks 18; assert ENT[8].vy > 30; up up; ticks 20; poke w_back 160; ticks 4; down up; ticks 18; assert ENT[8].vy < 20; up up; ticks 10",
    "mouse": "poke joy 0; " + go(0, 84) + "mouse 84 74 down; ticks 2; mouse 84 74 up; ticks 4; assert joy > 0; mouse 30 30 move; ticks 6",
    # off the end of the jetty: the camera follows him down, he swims up again, and on his own he finds the way out (at the river the camera rests 24 pixels down)
    "river_bed": go(7, 150) + "down right; ticks 60; up right; ticks 20; assert ENT[8].y > 3800; assert VID_CAMY == 32; assert near == 0; shot build/shots/river_bed1.png 6; key space 3; ticks 14; assert ENT[8].y < 3400; ticks 90; "
                 "assert VID_CAMY == 32; down left; ticks 70; up left; poke idle 9999; until ENT[8].y < 2600 260; ticks 60; assert ENT[8].y == 2560; assert VID_CAMY == 24",
    # the camera of the mine arrives where he stands
    "mine_camera": "poke best[3] 0; " + go(6, 588) + "until near == ACT_MINE 100; key space 3; until scene == 2 200; until go_m == 0 90; ticks 60; peek ENT[8].y; peek VID_CAMY; shot build/shots/mine_camera1.png 6; "
                   "down space; down down; ticks 90; up space; up down; ticks 40; peek ENT[8].y; peek VID_CAMY",
    # he writes code: the text stands in the drawn window
    "code": go(1, 74) + "until near == ACT_CODE 100; key space 3; ticks 150; shot build/shots/code1.png 6; ticks 100",
    # terminals of every kind come and go, the world goes on
    "terminals": "disconnect; ticks 170; connect 160 50 plain; ticks 12; every 1; ticks 8; key right 2; ticks 20; check; disconnect; ticks 170; connect 80 24; ticks 40; expect 160; check; resize 200 60; ticks 20; key left 2; "
                 "ticks 20; check; resize 160 50; ticks 20; key a 2; ticks 20; every 60",
    "away": "disconnect; ticks 170; minutes 47; ticks 3; connect; ticks 30; expect 47; ticks 20; check",
    "reset_in_a_frame": "every 1; down right; ticks 7; reset; ticks 9; up right; ticks 30; check; reset; ticks 4; reset; ticks 30; check; every 60",
}


def scene(name):
    c = Chip(name)
    c.do(SCENES[name])
    c.shot("scene_" + name)
    return c.end(not c.log, f"{len(SCENES[name].split(';'))} commands")


def life(name, start, clock):
    """nobody touches anything: he has to find something to do all the time, eat when he is hungry and stay in the world"""
    c = Chip(name)
    c.do(f"ticks {start}; poke idle 9999; sw 1 {clock}; poke minute {start * 37 % 1440}")
    was, since, longest, low, t, seen, maps = -1, 0, 0, 1000, 0, set(), set()
    while time.time() - c.t < LIMIT - 25:
        c.tick(10)
        t += 10
        act, m, food, x, y = c.peek("h_act", "h_map", "food", "ENT[8].x", "ENT[8].y")
        since = 0 if act != was else since + 10
        longest, low, was = max(longest, since * (act != 1)), min(low, food), act      # 1: at night he sleeps for hours
        seen.add(act)
        maps.add(m)
        if not 0 <= (x & 0xFFFF) >> 5 < c.peek(f"MAPTAB[{m}].dim") % 256 * 8 or not 0 <= y >> 5 < 124:
            return c.end(False, f"he has left the world at {x >> 5}, {y >> 5} on map {m} while doing {act}")
    c.shot(name)
    return c.end(longest < 1500 and low > 0 and len(seen) > 3, f"{t} ticks, activities {sorted(seen)} on maps {sorted(maps)}, the longest {longest} ticks, food never under {low}")


def rain_caller(name):
    """the gadget hums at eight in the evening, and before he gets up it has rained in the garden"""
    c = Chip(name)
    c.do("poke gadgets 14; " + go(5, 200) + "poke minute 1195; poke warp 1")
    wet = []
    for h in (1, 2, 3, 4, 5, 6):
        c.do(f"until minute == {h * 60 + 1} 500")
        wet.append(c.peek("rain"))
    c.do("poke warp 0; ticks 40")
    c.shot(name)
    return c.end(sum(r > 0 for r in wet) >= 2, f"rain at one, two .. six o'clock: {wet}")


def soak(name, start):
    """many days without anybody and without a terminal, a minute of the world in every tick: everything has to stay within its limits"""
    c = Chip(name, f"ticks {start}; poke idle 9999; poke story 2048")
    n, act, since, longest, few, many = 0, -1, 0, (0, 0), 999, 0
    seen = set()
    while time.time() - c.t < LIMIT - 40:
        c.do("poke idle 9999; poke warp 1; ticks 16")
        n += 16
        food, rest, fun, coins, level, a, m, x, y, day, minute, threads, live, bubble, ui, go_m = c.peek(
            "food", "rest", "fun", "coins", "level", "h_act", "h_map", "ENT[8].x", "ENT[8].y", "day", "minute", "SYS_THREADS", "LTOTAL", "note_in", "ui_by", "go_m")
        since = 0 if a != act else since + 16
        act, longest, few, many = a, max(longest, (since * (a != 1), a)), min(few, live), max(many, live)
        seen.add(a)
        bag, heart = c.peek(*[f"bag[{i}]" for i in range(0, 40, 3)]), c.peek(*[f"heart[{i}]" for i in range(11)])
        wide = c.peek(f"MAPTAB[{m}].dim") % 256 * 8
        wrong = [w for w, bad in (("needs", not all(0 <= v <= 1000 for v in (food, rest, fun))), ("coins", not 0 <= coins <= 9999), ("level", not 1 <= level < 400), ("clock", not 0 <= minute < 1440),
                                  ("place", go_m == 0 and not (0 <= (x & 0xFFFF) >> 5 < wide and 0 <= y >> 5 < 128)), ("threads", not 14 <= threads <= 31), ("bag", not all(0 <= v <= 99 for v in bag)),
                                  ("friends", not all(0 <= v <= 100 for v in heart)), ("activity", longest[0] > 3000)) if bad]
        if wrong:
            return c.end(False, f"after {n} ticks, day {day}: {wrong}: {(food, rest, fun, coins, level, a, m, x >> 5, y >> 5, minute, threads, live)} {bag} {heart}")
    c.do("poke warp 0; connect; ticks 60; check")
    c.shot(name)
    day, level, coins = c.peek("day", "level", "coins")
    return c.end(day >= n // 1440, f"{n} ticks, day {day}, level {level}, {coins} coins, {len(seen)} activities, the longest {longest[0]} ticks (number {longest[1]}), {few} to {many} creatures")


BOTS = {
    "runner": runner, "runner_fast": lambda n: runner(n, 0), "bugs": bugs, "bugs_late": lambda n: bugs(n, 0, build=4),
    "circuit": lambda n: circuit(n, 0, 2), "circuit_gate": lambda n: circuit(n, 4), "circuit_ring": lambda n: circuit(n, 8),
    "tank_moss": tank, "tank_steam": lambda n: tank(n, 1), "tank_fire": lambda n: tank(n, 2), "tank_smoke": lambda n: tank(n, 3),
    "fishing": fishing, "fishing_slow": lambda n: fishing(n, 2600, 8), "mine": mine, "says": says, "thunder": thunder, "owl": owl, "door": door, "rain_caller": rain_caller, **{f"tour_{k}": (lambda n: tour(n, int(n[-1]))) for k in range(4)},
    "first_day_0": lambda n: first_day(n, 0), "first_day_1": lambda n: first_day(n, 1),
    **{f"hand_{k}": (lambda n: hand(n, int(n[-1]))) for k in range(8)}, **{f"leave_{k:02}": (lambda n: leave(n, int(n[-2:]))) for k in range(14)},
    **{f"alone_{k:02}": (lambda n: alone(n, int(n[-2:]))) for k in range(12)}, **{k: (lambda n: event(n, *EVENTS[n])) for k in EVENTS},
    **{k: scene for k in SCENES}, "life_a": lambda n: life(n, 13, 0), "life_b": lambda n: life(n, 17, 1), "life_c": lambda n: life(n, 29, 1), "life_d": lambda n: life(n, 43, 1),
    **{f"soak_{k}": (lambda n: soak(n, 7 + 10 * int(n[-1]))) for k in range(6)},
}

if __name__ == "__main__":
    args = sys.argv[1:]
    lang = "zh"
    if args[:1] == ["--lang"]:
        lang, args = args[1], args[2:]
    os.makedirs("build/shots", exist_ok=True)
    if subprocess.run(["bash", "sim/run.sh", "--lang", lang, "-c", "ticks 1"]).returncode:
        sys.exit(1)
    pids, todo, bad = {}, args or list(BOTS), 0
    while pids or todo:
        if not todo or len(pids) >= JOBS:
            pid, st = os.wait()
            n = pids.pop(pid)
            bad += st != 0
            if os.WIFSIGNALED(st):
                print(f"FAILED {n}: not finished after {LIMIT} s", flush=True)
            continue
        n = todo.pop(0)
        pid = os.fork()
        if not pid:
            signal.alarm(LIMIT)                               # nobody plays for ever
            ok = 0
            try:
                ok = BOTS[n](n)
            except BaseException as e:                        # noqa: B902
                print(f"FAILED {n}: {type(e).__name__} {e} at line {e.__traceback__.tb_next.tb_lineno if e.__traceback__.tb_next else 0}", flush=True)
            os._exit(0 if ok else 1)
        pids[pid] = n
    print("all passed" if not bad else f"{bad} failed")
    sys.exit(bad > 0)
