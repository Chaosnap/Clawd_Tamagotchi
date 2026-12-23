#!/usr/bin/env python3
"""entity_engine against tb/ref/motion.py on random maps, plus the rule that a body never ends up inside a solid tile."""
import os, random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "ref"))
import motion
from motion import ACTIVE, PHYS, GRAV, TILE, BOUNCE, STEP, FACE, SENSE, Map, Regs
EXE = os.path.abspath(sys.argv[1]); BASE = os.path.join(os.path.dirname(EXE), "runs"); os.makedirs(BASE, exist_ok=True)


def scenario(seed, ticks=40):
    R = random.Random(seed); cmd = []; maps = []; base = R.randrange(20)
    for i in range(4):
        wrap = i == 1 or (i == 2 and R.random() < .5); w = R.choice([64, 128]) if wrap else R.randint(10, 60); h = R.randint(5, 14 if w == 128 else 20)
        d = R.choice([.05, .15, .3]); cells = [[R.choices([0, 1, 2, 3], [.95 - d, d, .04, .01])[0] << 14 | R.randrange(1024) for _ in range(w)] for _ in range(h)]
        if base + w * h > 4096: h = (4096 - base) // w; cells = cells[:h]
        maps.append(Map(base, w, h, wrap, cells)); cmd += [f"W {0x1540 + 2 * i:x} {base:x}", f"W {0x1541 + 2 * i:x} {wrap << 15 | h << 8 | w:x}"]
        for y in range(h):
            for x in range(w): cmd.append(f"W {0x4000 + base + y * w + x:x} {cells[y][x]:x}")
        base += w * h
    maps += [Map(0, 0, 0, False, [])] * 12
    r = Regs(); r.grav, r.vmax, r.fric = R.randint(0, 20), R.choice([160, 224, 100]), R.randint(0, 9)
    a, b = sorted(R.sample(range(1024), 2)); r.water = (a, b); a, b = sorted(R.sample(range(1024), 2)); r.ladder = (a, b)
    for i, v in enumerate([r.grav, r.vmax, r.fric, *r.water, *r.ladder]): cmd.append(f"W {0x1430 + i:x} {v:x}")
    ents = []
    for i in range(64):
        mi = R.randrange(4); m = maps[mi]; hw, hh = R.randint(0, R.choice([3, 14, 40])), R.randint(0, R.choice([4, 24, 50]))
        fl = R.randrange(65536) & ~(PHYS | TILE | ACTIVE | GRAV | BOUNCE | STEP | SENSE) | sum(b for b, p in ((ACTIVE, .85), (PHYS, .85), (TILE, .9), (GRAV, .5), (BOUNCE, .2), (STEP, .5), (SENSE, .7)) if R.random() < p)
        e = [0] * 16
        for _ in range(60):
            px = R.randint(hw, max(hw, m.w * 8 - hw)) + (R.randrange(-1, 2) * m.w * 8 if m.wrap else 0); py = R.randint(-10, m.h * 8)
            e = [(px << 5 | R.randrange(32)) & 0xFFFF, (py << 5 | R.randrange(32)) & 0xFFFF, R.randrange(-60, 60) & 0xFFFF, R.randrange(-60, 60) & 0xFFFF, fl, R.randrange(2) << 15 | R.randrange(2048) << 4 | mi, R.randrange(65536),
                 R.randrange(65536), R.randrange(65536), R.randrange(32) << 4 | R.randrange(16), hh << 8 | hw, R.randrange(65536), R.randrange(65536), R.randrange(65536), R.randrange(65536), R.randrange(65536)]
            if -1024 <= px < 1024 and not motion.solid_overlap(e, m): break
        else: e[4] &= ~ACTIVE
        ents.append(e)
    want, clean = [], []
    for i, e in enumerate(ents): cmd += [f"W {0x1000 + i * 16 + k:x} {v:x}" for k, v in enumerate(e)]
    for t in range(ticks):
        for i, e in enumerate(ents):       # scripts push the bodies around
            for k, big in ((2, 300), (3, 300)):
                if R.random() < .2: e[k] = R.choice([0, R.randint(-big, big), R.choice((-255, 255, 32767, -32768)), R.randint(-40, 40)]) & 0xFFFF; cmd.append(f"W {0x1000 + i * 16 + k:x} {e[k]:x}")
            if R.random() < .05: e[8] |= 0x80; cmd.append(f"W {0x1008 + i * 16:x} {e[8]:x}")
        fz = R.random() < .1; cmd += [f"X 0 {int(fz)}", "S", "R 1000 1024", "R 1b00 256"]
        inside = [motion.solid_overlap(e, maps[e[5] & 15]) for e in ents]
        motion.tick(ents, maps, r, fz)
        for i, e in enumerate(ents):
            if e[4] & 11 == 11 and not inside[i] and motion.solid_overlap(e, maps[e[5] & 15]): return None, f"seed {seed} tick {t}: entity {i} is inside a wall in the model"
        want += [v for e in ents for v in e] + [mask >> 16 * k & 0xFFFF for mask in motion.overlaps(ents, maps) for k in range(4)]
    return cmd, want


def run(seed):
    cmd, want = scenario(seed)
    if cmd is None: return want, 0, 0
    f = os.path.join(BASE, f"s{seed}.txt"); open(f, "w").write("\n".join(cmd) + "\n")
    out = subprocess.run([EXE, f"+script={f}", f"+verilator+seed+{seed + 1}"], capture_output=True, text=True, timeout=300).stdout; os.remove(f)
    if "FAIL" in out or "END" not in out: return f"seed {seed}: " + out[-300:], 0, 0
    got = [(int(a, 16), int(v, 16)) for a, v in re.findall(r"^R (\w+) (\w+)$", out, re.M)]
    if len(got) != len(want): return f"seed {seed}: {len(got)} values, expected {len(want)}", 0, 0
    for n, ((a, v), w) in enumerate(zip(got, want)):
        if v != w: return f"seed {seed} tick {n // 1280}: address {a:04x} (entity {(a - 0x1000) // 16} word {a % 16}) is {v:04x}, expected {w:04x}", 0, 0
    return None, len(got), int(re.search(r"CLOCKS (\d+)", out).group(1))


with ThreadPoolExecutor(6) as ex: res = list(ex.map(run, range(24)))
for e, _, _ in res:
    if e: print("FAIL", e)
if not any(e for e, _, _ in res): print(f"PASS {sum(n for _, n, _ in res)} words equal to the model, longest update {max(c for _, _, c in res)} clocks")
