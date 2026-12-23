#!/usr/bin/env python3
"""particle_engine against tb/ref/particles.py with random words that are known, then a drift check with free random numbers."""
import os, random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "ref"))
from motion import Map
from particles import Pool, s8
EXE = os.path.abspath(sys.argv[1]); BASE = os.path.join(os.path.dirname(EXE), "runs"); os.makedirs(BASE, exist_ok=True)


def scenario(seed):
    R = random.Random(seed); cmd = []; want = []; pool = Pool(); wrap = seed % 2 == 1; w = R.choice([64, 128]) if wrap else R.randint(20, 100); h = R.randint(8, 24)
    base = R.randrange(50); cells = [[R.choices([0, 1, 2, 3], [.8, .1, .07, .03])[0] << 14 | R.randrange(1024) for _ in range(w)] for _ in range(h)]; m = Map(base, w, h, wrap, cells)
    cmd += [f"W 154a {base:x}", f"W 154b {wrap << 15 | h << 8 | w:x}", "X 5 5"] + [f"W {0x4000 + base + y * w + x:x} {cells[y][x]:x}" for y in range(h) for x in range(w)]
    for i in range(16):
        for k, v in enumerate([R.choice([0, 8, 0xF0, R.randrange(256)]) | R.randrange(8) << 8 | R.choice([0, 8]) << 8 | R.choice([0, 0, 0, 1, 3, 7]) << 12, R.randrange(8192), R.randrange(4) << 12 | R.randrange(4096), R.randrange(4096)]):
            pool.ty[i][k] = v; cmd.append(f"W {0x1880 + i * 4 + k:x} {v:x}")
        for k, v in enumerate([R.randrange(0, w * 8), R.randrange(0, h * 8), R.randrange(65536), R.randrange(65536), R.randrange(4096), R.choice([0, 100, 256, 700, R.randrange(3000)]), R.randrange(16) << 8 | R.randrange(1, 60),
                               R.choice([0, 0, 5, 40]) << 8 | R.randrange(4)]):
            pool.em[i][k] = v; cmd.append(f"W {0x1800 + i * 8 + k:x} {v:x}")
    cam = [0, 0]
    for t in range(40):
        if R.random() < .3: cam = [R.randrange(-300, 900), R.randrange(-20, 100)]; cmd += [f"X 3 {cam[0]}", f"X 4 {cam[1]}"]
        if R.random() < .2: pool.wind = R.randrange(-127, 128); cmd.append(f"W 18c0 {pool.wind & 0xFFFF:x}")
        if R.random() < .3: i = R.randrange(16); v = R.randrange(1, 60) << 8 | R.randrange(4); pool.em[i][7] = v; cmd.append(f"W {0x1807 + 8 * i:x} {v:x}")
        if R.random() < .04: cmd += ["W 18c2 1", "X 0 0"]; pool.p = [[0] * 6 for _ in range(512)]; pool.live = 0
        rng = R.randrange(1 << 32); cmd += [f"X 1 {rng >> 16}", f"X 2 {rng & 0xFFFF}", "S"]; pool.tick(rng, cam, m)
        cmd += ["R 18c1 1", "R 18c3 1", "R 1800 128", "X 6 0", "X 7 0"]
        want += ["R 18c1 %04x" % pool.live, "R 18c3 %04x" % pool.drop] + ["R %04x %04x" % (0x1800 + i * 8 + k, v) for i, e in enumerate(pool.em) for k, v in enumerate(e)]
        want += ["Q %015x" % ((x & 65535) << 44 | (y & 65535) << 28 | (vx & 255) << 20 | (vy & 255) << 12 | l << 4 | k) if l else "dead" for x, y, vx, vy, l, k in pool.p]
        want += ["D %d %d %d" % q for q in pool.draw()] + ["D end"]
    return cmd, want


def sim(name, cmd):
    f = os.path.join(BASE, f"{name}.txt"); open(f, "w").write("\n".join(cmd) + "\n")
    out = subprocess.run([EXE, f"+script={f}"], capture_output=True, text=True, timeout=300).stdout; os.remove(f)
    return out


def run(seed):
    cmd, want = scenario(seed); out = sim(f"s{seed}", cmd)
    if "FAIL" in out or "END" not in out: return f"seed {seed}: " + out[-300:], 0, 0
    got = [("dead" if g[0] == "Q" and g[-3:-1] == "00" else g) for g in re.findall(r"^[QRD] .*$", out, re.M)]
    for n, (g, w) in enumerate(zip(got, want)):
        if g != w: return f"seed {seed} line {n}: {g}, expected {w}  (before: {got[max(0, n - 3):n]})", 0, 0
    if len(got) != len(want): return f"seed {seed}: {len(got)} lines, expected {len(want)}", 0, 0
    return None, len(got), int(re.search(r"CLOCKS (\d+)", out).group(1))


def drift(turb):
    """480 floating particles for 60 ticks: the cloud widens, but its centre stays."""
    cmd = ["X 8 1", "X 5 5", "W 154a 0", "W 154b 0", f"W 1880 {turb << 12:x}", "W 1881 600", "W 1800 50", "W 1801 30", "W 1802 0", "W 1803 0", "W 1804 0", "W 1805 0", "W 1806 ff", "W 1807 f000", "S", "W 1807 f000", "S"] + ["S"] * 60 + ["X 6 0"]
    out = sim(f"drift{turb}", cmd); q = [int(v, 16) for v in re.findall(r"^Q (\w+)$", out, re.M)]; q = [v for v in q if v >> 4 & 255]
    xs, ys = [(v >> 44) / 16 - 80 for v in q], [(v >> 28 & 65535) / 16 - 48 for v in q]
    mean = lambda a: sum(a) / len(a)
    sd = (sum(a * a for a in xs) / len(xs)) ** .5
    if len(q) != 480 or abs(mean(xs)) > 4 * sd / 480 ** .5 or abs(mean(ys)) > 4 * sd / 480 ** .5 or sd < .5: return f"turbulence {turb}: {len(q)} particles, mean {mean(xs):.2f} {mean(ys):.2f}, spread {sd:.2f}"
    return None


with ThreadPoolExecutor(6) as ex: res = list(ex.map(run, range(20))); dr = list(ex.map(drift, (1, 2, 3)))
bad = [e for e, _, _ in res if e] + [e for e in dr if e]
for e in bad: print("FAIL", e)
if not bad: print(f"PASS {sum(n for _, n, _ in res)} values equal to the model, no drift, longest update {max(c for _, _, c in res)} clocks")
