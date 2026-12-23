#!/usr/bin/env python3
"""palette_engine against tb/ref/palette.py: random colours, levels, themes and cycles, and the acknowledge rule."""
import os, random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "ref"))
from palette import Palette
EXE = os.path.abspath(sys.argv[1]); BASE = os.path.join(os.path.dirname(EXE), "runs"); os.makedirs(BASE, exist_ok=True)


def scenario(seed):
    R = random.Random(seed); p = Palette(); cmd = []; want = []; sent = [(0, 0, 0)] * 256
    def w(a, v): p.write(a, v); cmd.append(f"W {a:x} {v:x}")
    byte = lambda: R.choice([0, 255, 128, R.randrange(256), R.randrange(256)])
    for i in range(64): w(0x1580 + 2 * i, byte() << 8 | byte()); w(0x1581 + 2 * i, byte())
    for i in range(4): w(0x1500 + 4 * i, byte() << 8 | byte()); w(0x1501 + 4 * i, byte()); w(0x1502 + 4 * i, R.choice([0, byte() << 8 | byte()])); w(0x1503 + 4 * i, byte())
    for i in range(4): w(0x1519 + 2 * i, R.choice([0, 1, 2, 5])); w(0x1518 + 2 * i, R.choice([0, 0x8000]) | R.choice([0, 0x4000]) | R.randrange(8) << 8 | R.randrange(60))
    for t in range(12):
        for _ in range(R.randrange(4)):
            w(*R.choice([(0x1510, R.randrange(300)), (0x1511, R.choice([0, 0, R.randrange(256)])), (0x1512, R.randrange(4)), (0x1513, R.randrange(200)), (0x1514 + R.randrange(4), R.randrange(65536)),
                         (0x1518 + 2 * R.randrange(4), 0x8000 | R.randrange(8) << 8 | R.randrange(64)), (0x1580 + 2 * R.randrange(64), R.randrange(65536))]))
        if R.random() < .8: cmd.append("S"); p.step()
        else: cmd.append("X 0 0")
        cur = p.table(); cmd.append("X 1 0")
        for i in range(256):
            d = max(abs(a - b) for a, b in zip(cur[i], sent[i])); want.append("P %d %02x%02x%02x %d %d" % (i, *sent[i], d >= 2, d >= 1))
        for i in R.sample(range(256), R.choice([0, 40, 256])): sent[i] = cur[i]; cmd.append(f"X 2 {i}")
    for a in list(range(0x1500, 0x1520)) + list(range(0x1580, 0x1600)):
        cmd.append(f"R {a:x} 1")
        v = (p.lvl[a & 15] if a < 0x1510 else (p.fade, p.flash, p.theme, p.sat)[a & 3] if a < 0x1514 else p.unlit >> 16 * (a & 3) & 0xFFFF if a < 0x1518
             else p.cyc[a >> 1 & 3]["per" if a & 1 else "sel"] if a < 0x1520 else p.base[a >> 1 & 63][2] if a & 1 else p.base[a >> 1 & 63][0] << 8 | p.base[a >> 1 & 63][1])
        want.append("R %04x %04x" % (a, v))
    return cmd, want


def run(seed):
    cmd, want = scenario(seed); f = os.path.join(BASE, f"s{seed}.txt"); open(f, "w").write("\n".join(cmd) + "\n")
    out = subprocess.run([EXE, f"+script={f}"], capture_output=True, text=True, timeout=300).stdout; os.remove(f)
    if "FAIL" in out or "END" not in out: return f"seed {seed}: " + out[-300:], 0
    got = re.findall(r"^[PR] .*$", out, re.M)
    if len(got) != len(want): return f"seed {seed}: {len(got)} lines, expected {len(want)}", 0
    for n, (g, w) in enumerate(zip(got, want)):
        if g != w: return f"seed {seed} line {n} (round {n // 256}): {g}, expected {w}", 0
    return None, len(got)


with ThreadPoolExecutor(6) as ex: res = list(ex.map(run, range(24)))
for e, _ in res:
    if e: print("FAIL", e)
if not any(e for e, _ in res): print(f"PASS {sum(n for _, n in res)} colours and registers equal to the model")
