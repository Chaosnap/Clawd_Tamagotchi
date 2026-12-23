#!/usr/bin/env python3
"""life_engine against tb/ref/life.py with known random words, then a free-running world: schools stay together, grazers find a balance."""
import os, random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "ref"))
from life import Life
EXE = os.path.abspath(sys.argv[1]); BASE = os.path.join(os.path.dirname(EXE), "runs"); os.makedirs(BASE + "/mem", exist_ok=True)
FORMS = [random.Random(i).getrandbits(64) for i in range(32)]; open(BASE + "/mem/life_forms.mem", "w").write("\n".join("%016x" % f for f in FORMS) + "\n")


def species(R, eco):
    x0, y0 = R.randrange(0, 900), R.randrange(0, 200)
    return [R.randrange(1, 90) << 8 | 1 | R.choice([0, 2]) | R.choice([0, 0, 4]) | R.choice([0, 8]) | (16 if eco else 0) | R.choice([0, 32, 64, 96]) | R.choice([0, 128]),
            R.randrange(8) << 12 | R.randrange(8) << 8 | R.randrange(8) << 4 | R.randrange(5), x0, x0 + R.randrange(8, 1000), y0, y0 + R.randrange(4, 200), R.randrange(20, 120) << 8, R.randrange(65536)]


def scenario(seed):
    R = random.Random(seed); m = Life(); cmd = []; want = []
    def setw(a, v): cmd.append(f"W {a:x} {v & 65535:x}")
    for i in range(8):
        m.spec[i] = species(R, R.random() < .7); m.hue[i] = R.randrange(64); setw(0x1968 + i, m.hue[i])
        for k, v in enumerate(m.spec[i]): setw(0x1900 + 8 * i + k, v)
    for i in range(1024): m.veg[i] = R.choice([0, 7, 8, 60, 255]) | R.randrange(256) << 8; setw(0x1C00 + i, m.veg[i])
    tick = R.randrange(65536)
    for t in range(70):
        if R.random() < .2: m.night, m.eco = R.randrange(2), int(R.random() < .85); setw(0x1950, m.eco << 2 | m.night)
        if R.random() < .3:
            i = R.randrange(4); m.attr[i] = [R.randrange(1500), R.randrange(300), R.randrange(65536), R.choice([0, 0x8000, 0x8000, 0xC000]) | R.randrange(3)]
            for k, v in enumerate(m.attr[i]): setw(0x1940 + 4 * i + k, v)
        if R.random() < .1: m.clear.add(k := R.randrange(8)); setw(0x195C, k)
        if R.random() < .02: m.clear |= set(range(8)); setw(0x195C, 8)
        if R.random() < .2: m.kill = R.randrange(384); setw(0x195B, m.kill)
        for _ in range(R.choice([0, 0, 1, 1, 3]) if t else 4):
            s = R.randrange(8); q = (R.choice([1, 5, 60, 0]) if t else 40, R.randrange(3) if R.random() < .9 else 9, s, R.randrange(1200), R.randrange(400), R.choice([0xFFFF, R.randrange(4096)]))
            for a, v in ((0x1951, q[3]), (0x1952, q[4]), (0x1953, q[5]), (0x1954, q[0] << 8 | q[1] << 4 | q[2])): setw(a, v)
            if len(m.queue) < 4: m.queue.append(q)
        if R.random() < .3: m.query = (R.randrange(1000), R.randrange(300), R.randrange(256), R.randrange(3)); setw(0x1955, m.query[0]); setw(0x1956, m.query[1]); setw(0x1957, m.query[2] << 8 | m.query[3] << 4)
        if R.random() < .3:
            for _ in range(20): i = R.randrange(1024); m.veg[i] = R.randrange(65536); setw(0x1C00 + i, m.veg[i])
        tick = tick + 1 & 65535; rng = R.getrandbits(32) & (0x3FFFFFFF if R.random() < .5 else 0xFFFFFFFF); cmd += [f"X 1 {rng >> 16}", f"X 2 {rng & 65535}", f"X 3 {tick}", "S"]; m.tick(rng, tick)
        cmd += ["R 1958 3", "R 195d 3", "R 1960 8", "X 6 0"]
        want += ["R %04x %04x" % (0x1958 + i, v) for i, v in enumerate(m.near)] + ["R %04x %04x" % (0x195D + i, v) for i, v in enumerate((m.births, m.deaths, sum(m.pop)))]
        want += ["R %04x %04x" % (0x1960 + i, v) for i, v in enumerate(m.pop)] + ["Q %018x" % m.word(i) for i in range(384)]
        if t % 5 == 0: v = R.randrange(3); cmd += [f"X 5 {v}", "X 7 0", "R 1c00 1024"]; want += ["D %d %d %d" % q for q in m.draw(v, tick, FORMS)] + ["D end"] + ["R %04x %04x" % (0x1C00 + i, v) for i, v in enumerate(m.veg)]
    return cmd, want


def sim(name, cmd):
    f = os.path.join(BASE, f"{name}.txt"); open(f, "w").write("\n".join(cmd) + "\n")
    out = subprocess.run([EXE, f"+script={f}"], cwd=BASE, capture_output=True, text=True, timeout=300).stdout; os.remove(f)
    return out


def run(seed):
    cmd, want = scenario(seed); out = sim(f"s{seed}", cmd)
    if "FAIL" in out or "END" not in out: return f"seed {seed}: " + out[-300:], 0, 0, 0
    got = re.findall(r"^[QRD] .*$", out, re.M)
    for n, (g, w) in enumerate(zip(got, want)):
        if g != w: return f"seed {seed} line {n}: {g}, expected {w}  (before: {got[max(0, n - 3):n]})", 0, 0, 0
    if len(got) != len(want): return f"seed {seed}: {len(got)} lines, expected {len(want)}", 0, 0, 0
    return None, len(got), int(re.search(r"CLOCKS (\d+)", out).group(1)), sum(1 for w in want if w[0] == "D")


def world():
    """Fish in a pond and beetles on a meadow for two minutes."""
    cmd = ["X 8 1"]
    for i, s in ((0, [12 << 8 | 0x63, 0x0452, 100, 484, 56, 96, 40 << 8, 0x1000]), (1, [6 << 8 | 0x75, 0x0002, 0, 512, 40, 80, 80 << 8, 0])): cmd += [f"W {0x1900 + 8 * i + k:x} {v:x}" for k, v in enumerate(s)]
    cmd += [f"W {0x1C00 + 128 + i:x} 40" for i in range(64)] + ["W 1950 4", "W 1951 280", "W 1952 76", "W 1953 ffff", "W 1954 2800", "W 1951 100", "W 1952 80", "W 1954 1411"]
    pops, xs = [], []
    for t in range(3600):
        cmd += [f"X 3 {t}", "S"]
        if t % 30 == 0: cmd += [f"R 1961 1"] + [f"W {0x1C00 + 128 + (t // 30 * 7 + j * 5) % 64:x} 28" for j in range(8)]
    cmd += ["X 6 0"]; out = sim("world", cmd); pops = [int(v, 16) for v in re.findall(r"^R 1961 (\w+)$", out, re.M)]
    fish = [w for w in (int(v, 16) for v in re.findall(r"^Q (\w+)$", out, re.M)) if w >> 64 and w >> 45 & 7 == 0]; xs = [(w & 0x7FFF) / 16 for w in fish]
    mean = sum(xs) / max(1, len(xs)); sd = (sum((x - mean) ** 2 for x in xs) / max(1, len(xs))) ** .5; speed = [((w >> 29 & 255) ^ 128) - 128 for w in fish]
    if len(fish) != 40 or sd > 60 or not 10 <= min(pops[60:]) <= max(pops) <= 80 or not any(speed): return f"world: {len(fish)} fish, spread {sd:.0f} px, beetles {min(pops)}..{max(pops)}", ""
    return None, f"school of 40 within {sd:.0f} px, beetles between {min(pops[60:])} and {max(pops[60:])}"


with ThreadPoolExecutor(6) as ex: w = ex.submit(world); res = list(ex.map(run, range(20))); w = w.result()
bad = [r[0] for r in res if r[0]] + [w[0]] * bool(w[0])
for e in bad: print("FAIL", e)
if not bad: print(f"PASS {sum(r[1] for r in res)} values equal to the model ({sum(r[3] for r in res)} pixels), longest update {max(r[2] for r in res)} clocks; {w[1]}")
