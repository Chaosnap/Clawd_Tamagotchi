#!/usr/bin/env python3
"""ca_engine against tb/ref/sand.py with known random words, then physics with free random numbers."""
import os, random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "ref"))
from sand import *
EXE = os.path.abspath(sys.argv[1]); BASE = os.path.join(os.path.dirname(EXE), "runs"); os.makedirs(BASE, exist_ok=True)


def sim(name, cmd):
    f = os.path.join(BASE, f"{name}.txt"); open(f, "w").write("\n".join(cmd) + "\n")
    out = subprocess.run([EXE, f"+script={f}"], capture_output=True, text=True, timeout=300).stdout; os.remove(f)
    return out


def scenario(seed):
    R = random.Random(seed); m = Sand(); cmd = []; want = []; mc = [R.randrange(4096) for _ in range(16)]; tick = R.randrange(65536); ox = oy = 0
    def w(a, v): cmd.append(f"W {a:x} {v & 65535:x}")
    for i, v in enumerate(mc): w(0x18F0 + i, v)
    def setrng():
        v = R.getrandbits(32)
        if R.random() < .5: v &= ~(R.choice([4, 28, 508]))                       # make rare reactions happen
        if R.random() < .3: v &= ~0xE00
        cmd.extend([f"X 1 {v >> 16}", f"X 2 {v & 65535}"]); return v
    kinds = R.sample(range(16), R.choice([3, 5, 16]))
    for i in range(60):                                                          # a colourful start: many overlapping boxes and blobs
        rng = setrng(); q = (R.choice([1, 4]), R.randrange(170), R.randrange(100), R.choice([1, 3, 9, 40]), R.choice([1, 3, 9, 40]), R.choice([255, 255, 128, 30]), R.random() < .3, R.choice(kinds))
        for a, v in zip(range(0x18E3, 0x18E7), q[1:5]): w(a, v)
        w(0x18E7, q[5] << 8 | q[6] << 4 | q[7]); w(0x18E8, q[0]); cmd.append("X 5 0"); m.command(*q, rng)
    for t in range(14):
        rule, gens, sel = int(seed % 5 == 4), R.choice([0, 1, 1, 2, 4]), R.randrange(16); tick += R.randrange(9)
        if t % 4 == 0: ox, oy = R.randrange(-300, 900), R.randrange(-90, 200); w(0x18E1, ox); w(0x18E2, oy)
        w(0x18E0, 32 | rule << 4 | gens); w(0x18EB, sel); rng = setrng(); cmd += [f"X 3 {tick & 65535}", "S", "X 6 0", "R 18ec 1"]
        for _ in range(gens): m.generation(rng, rule, sel)
        want += ["G " + "".join("%x" % v for v in row) for row in m.g] + ["R 18ec %04x" % m.count]
        if t % 5 == 0: cmd += ["X 7 0", "R 18ec 1"]; want += ["D %d %d %d" % q for q in m.draw(ox, oy, mc, tick, sel)] + ["D end", "R 18ec %04x" % m.count]
        for _ in range(3):                                                       # several commands without waiting
            q = (R.choice([1, 2, 4, 4]), R.randrange(165), R.randrange(98), R.randrange(0, 40), R.randrange(0, 40), 255, R.random() < .3, R.randrange(16))
            for a, v in zip(range(0x18E3, 0x18E7), q[1:5]): w(a, v)
            w(0x18E7, q[5] << 8 | q[6] << 4 | q[7]); w(0x18E8, q[0]); m.command(*q, rng)
        if R.random() < .05: w(0x18E8, 3); m.command(3, 0, 0, 0, 0, 0, 0, 0, 0)
        cmd += ["X 5 0", "R 18e9 2", "X 6 0"]; want += ["R 18e9 %04x" % m.val, "R 18ea 0000"] + ["G " + "".join("%x" % v for v in row) for row in m.g]
    return cmd, want


def run(seed):
    cmd, want = scenario(seed); out = sim(f"s{seed}", cmd)
    if "FAIL" in out or "END" not in out: return f"seed {seed}: " + out[-300:], 0, 0
    got = re.findall(r"^[GRD] .*$", out, re.M)
    for n, (g, w) in enumerate(zip(got, want)):
        if g != w: return f"seed {seed} line {n}: {g}\n expected {w}  (before: {got[max(0, n - 2):n]})", 0, 0
    if len(got) != len(want): return f"seed {seed}: {len(got)} lines, expected {len(want)}", 0, 0
    return None, sum(160 if w[0] == "G" else 1 for w in want), int(re.search(r"CLOCKS (\d+)", out).group(1))


def box(x, y, w, h, m, p=255): return [f"W 18e3 {x:x}", f"W 18e4 {y:x}", f"W 18e5 {w:x}", f"W 18e6 {h:x}", f"W 18e7 {p << 8 | 16 | m:x}", "W 18e8 1", "X 5 0"]
def grid(out): return [[int(c, 16) for c in r] for r in re.findall(r"^G (\w+)$", out, re.M)]


def physics():
    bad = []
    g = grid(sim("mix", ["X 8 1"] + box(20, 10, 100, 60, SAND, 60) + box(20, 10, 100, 60, WATER, 90) + box(20, 10, 100, 60, OIL, 90) + ["X 6 0", "W 18e0 2"] + ["S"] * 900 + ["X 6 0"]))
    n = [sum(r.count(m) for r in q) for q in (g[:96], g[96:]) for m in (SAND, WATER, OIL)]; g = g[96:]
    if n[:3] != n[3:]: bad.append(f"materials are not conserved: {n}")
    mean = [sum(y * r.count(m) for y, r in enumerate(g)) / sum(r.count(m) for r in g) for m in (SAND, WATER, OIL)]
    if not mean[0] > mean[1] + 2 > mean[2] + 4: bad.append(f"no layers: mean rows {mean}")
    out = sim("burn", ["X 8 1", "W 18eb a"] + box(0, 80, 160, 1, WALL) + box(30, 50, 100, 30, WOOD) + box(40, 49, 60, 1, FIRE) + ["W 18e0 2"] + ["S"] * 900 + ["X 6 0"]); left = sum(r.count(WOOD) for r in grid(out))
    if left > 600: bad.append(f"wood does not burn: {left} of 3000 left")
    out = sim("steam", ["X 8 1"] + box(40, 20, 80, 1, WALL) + box(76, 40, 8, 8, STEAM) + ["W 18e0 2"] + ["S"] * 50 + ["X 6 0"]); g = grid(out)
    if sum(r.count(STEAM) for r in g[40:]) > 6: bad.append("steam does not rise")
    g = grid(sim("critters", ["X 8 1"] + box(30, 20, 60, 50, WALL) + ["W 18e7 ff00", "W 18e3 1f", "W 18e4 15", "W 18e5 3a", "W 18e6 30", "W 18e8 1", "X 5 0"] + box(31, 21, 58, 48, SAND, 40) + box(31, 21, 58, 48, WATER, 20) + ["X 6 0", "W 18e0 12"] + ["S"] * 600 + ["X 6 0"]))
    n = [[sum(r.count(m) for r in q) for m in (SAND, WATER, WALL)] for q in (g[:96], g[96:])]
    if n[0] != n[1] or min(n[0]) < 100: bad.append(f"critters are not conserved: {n}")
    if g[:96] == g[96:] or any(g[96 + y][x] not in (E, WALL) for y in range(96) for x in range(160) if not (30 <= x < 90 and 20 <= y < 70)): bad.append("critters stand still or get out")
    return bad, f"wood burns down to {left / 30:.0f}%, layers at rows {mean[2]:.0f}/{mean[1]:.0f}/{mean[0]:.0f}"


with ThreadPoolExecutor(6) as ex: ph = ex.submit(physics); res = list(ex.map(run, range(20))); ph = ph.result()
bad = [r[0] for r in res if r[0]] + ph[0]
for e in bad: print("FAIL", e)
if not bad: print(f"PASS {sum(r[1] for r in res)} cells and values equal to the model, longest tick {max(r[2] for r in res)} clocks (4 generations); {ph[1]}")
