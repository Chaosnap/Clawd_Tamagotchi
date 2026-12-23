#!/usr/bin/env python3
"""path_engine against tb/ref/flow.py: random maps, modes, windows and targets, several fields at once, old fields stay readable."""
import os, random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "ref"))
from motion import Map
from flow import field
EXE = os.path.abspath(sys.argv[1]); BASE = os.path.join(os.path.dirname(EXE), "runs"); os.makedirs(BASE, exist_ok=True)


N = 2         # parameter FIELDS of path_engine


def scenario(seed):
    R = random.Random(seed); cmd = []; want = []; maps = []; base = 0; stat = [None] * N; lad = (R.randrange(20), R.randrange(20, 40))
    cmd += [f"W 1435 {lad[0]:x}", f"W 1436 {lad[1]:x}"]
    for i in range(3):
        wrap = R.random() < .5; w = 64 if wrap else R.randint(10, 70); h = R.randint(6, 50); dens = R.choice([.05, .2, .35, .45])
        cells = [[R.choices([0, 1, 2, 3], [1 - dens, dens * .7, dens * .2, dens * .1])[0] << 14 | R.randrange(1024 if R.random() < .5 else 60) for _ in range(w)] for _ in range(h)]
        if R.random() < .3: cells = [[(1 << 14 if y % 2 and x != ((w - 1) if y // 2 % 2 else 0) else 0) | 900 for x in range(w)] for y in range(h)]          # a long winding corridor
        maps.append(Map(base, w, h, wrap, cells)); cmd += [f"W {0x1540 + 2 * i:x} {base:x}", f"W {0x1541 + 2 * i:x} {wrap << 15 | h << 8 | w:x}"]
        cmd += [f"W {0x4000 + base + y * w + x:x} {cells[y][x]:x}" for y in range(h) for x in range(w)]; base += w * h
    old = [[0] * 1024 for _ in range(N)]
    for t in range(8):
        todo = R.sample(range(N), R.choice([1, 1, 2, N])); new = {}
        for i in todo:
            mi = R.randrange(3); m = maps[mi]; org = (R.randrange(0, m.w), R.randrange(0, m.h)) if R.random() < .6 else (0, 0); mode = R.randrange(3)
            if R.random() < .1: org = (R.randrange(256), R.randrange(256))
            tg = (min(255, org[0] + R.randrange(32)), min(255, org[1] + R.randrange(32))) if R.random() < .9 else (R.randrange(256), R.randrange(256))
            if m.wrap and tg[0] >= m.w: tg = (tg[0] % m.w, tg[1])
            if m.wrap: org = (org[0] % m.w, org[1])
            cmd += [f"W {0x1980 + 4 * i:x} {tg[1] << 8 | tg[0]:x}", f"W {0x1981 + 4 * i:x} {org[1] << 8 | org[0]:x}", f"W {0x1982 + 4 * i:x} {0x8000 | mode << 4 | mi:x}"]
            new[i] = [v for row in field(m, tg, org, mode, lad) for v in row]
        if len(todo) == 1:                                                        # while it works, readers see the old field
            i = todo[0]; cmd += [f"X 2 {R.randrange(50, 1700)}", f"R {0x1983 + 4 * i:x} 1", f"R {0x3000 + 1024 * i:x} 64"]; want += ["R %04x %04x" % (0x1983 + 4 * i, 1 | (stat[i] is not None) << 1)] + ["R %04x %04x" % (0x3000 + 1024 * i + k, old[i][k]) for k in range(64)]
        cmd += [f"X 1 {int(len(todo) == 1)}"]
        for i in new: old[i] = new[i]; stat[i] = 1
        for i in range(N): cmd += [f"R {0x1983 + 4 * i:x} 1", f"R {0x3000 + 1024 * i:x} 1024"]; want += ["R %04x %04x" % (0x1983 + 4 * i, 2 if stat[i] else 0)] + ["R %04x %04x" % (0x3000 + 1024 * i + k, v) for k, v in enumerate(old[i])]
    return cmd, want


def run(seed):
    cmd, want = scenario(seed); f = os.path.join(BASE, f"s{seed}.txt"); open(f, "w").write("\n".join(cmd) + "\n")
    out = subprocess.run([EXE, f"+script={f}"], capture_output=True, text=True, timeout=300).stdout; os.remove(f)
    if "FAIL" in out or "END" not in out: return f"seed {seed}: " + out[-300:], 0, 0, 0
    got = re.findall(r"^R .*$", out, re.M)
    for n, (g, w) in enumerate(zip(got, want)):
        if g != w: return f"seed {seed} line {n}: {g}, expected {w}", 0, 0, 0
    if len(got) != len(want): return f"seed {seed}: {len(got)} lines, expected {len(want)}", 0, 0, 0
    return None, len(got), int(re.search(r"CLOCKS (\d+)", out).group(1)), max(int(w.split()[2], 16) >> 3 for w in want)


with ThreadPoolExecutor(6) as ex: res = list(ex.map(run, range(30)))
bad = [r[0] for r in res if r[0]]
for e in bad: print("FAIL", e)
if not bad: print(f"PASS {sum(r[1] for r in res)} field words equal to the model, one field takes at most {max(r[2] for r in res)} clocks, longest way {max(r[3] for r in res)} steps")
