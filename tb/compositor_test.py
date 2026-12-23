#!/usr/bin/env python3
"""Whole frames of the compositor against tb/ref/compose.py: random maps, sprites in all poses, backdrops, plots and lights."""
import os, random, re, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "ref"))
from compose import Frame, signed
EXE = os.path.abspath(sys.argv[1]); BASE = os.path.join(os.path.dirname(EXE), "runs"); MEM = os.path.join(BASE, "mem")
R0 = random.Random(1)
def word(): return sum((R0.randrange(1, 16) if R0.random() < .7 else 0) << 4 * i for i in range(8))
GFX = [word() for _ in range(14336)]; SUBPAL = [R0.randrange(64) for _ in range(512)]; HILLS = [R0.randrange(10, 50) << 8 | R0.randrange(20, 70) for _ in range(256)]


def scenario(seed, frames=12):
    R = random.Random(seed); cmd = []; want = []; wrap = seed % 2; w = R.choice([64, 128]) if wrap else R.randint(12, 90); h = R.randint(8, 30); base = R.randrange(100); mp = R.randrange(16)
    tiles = [R.choices([0, 1, 2, 3], [.5, .3, .1, .1])[0] << 14 | (R.randrange(16) << 10 | R.randrange(1024) if R.random() < .6 else 0) for _ in range(w * h)]
    f = Frame(GFX, SUBPAL, HILLS, tiles, (w, h, wrap)); f.map = mp; f.ents = [[0] * 16 for _ in range(64)]; cam = [0, 0]; old = None
    def wr(a, v): cmd.append(f"W {a:x} {v & 65535:x}")
    wr(0x1540 + 2 * mp, base); wr(0x1541 + 2 * mp, wrap << 15 | h << 8 | w)
    for i, v in enumerate(tiles): wr(0x4000 + base + i, v)
    for n in range(frames):
        cam = [cam[0] + R.randrange(-45, 46), cam[1] + 2 * R.randrange(-22, 23)] if n and R.random() < .7 else [R.randrange(-200, w * 8 + 100) if R.random() < .5 else R.randrange(0, max(1, w * 8 - 160)), 2 * R.randrange(-40, h * 4)]
        f.cam = tuple(cam); f.mode = R.randrange(5); f.bg = tuple(R.randrange(65536) for _ in range(3)); f.stars = R.choice([0, 200, 255]); f.layers = 0x1FF if R.random() < .6 else R.randrange(512); f.ambient = R.choice([0, 16, 32, 48, R.randrange(64)])
        if f.mode == 1: f.bg = (R.randrange(40, 200) | R.randrange(256) << 8, R.randrange(256), f.bg[2])
        if f.mode == 2: f.bg = (f.bg[0], f.bg[1], R.randrange(120))
        for a, v in zip(range(0x1480, 0x148B), (cam[0], cam[1], mp, f.mode, *f.bg, f.stars, 0, f.layers, f.ambient)): wr(a, v)
        if R.random() < .5:
            f.unlit = R.getrandbits(64) & R.getrandbits(64)
            for i in range(4): wr(0x1514 + i, f.unlit >> 16 * i)
        if R.random() < .3:
            for _ in range(20): i = R.randrange(512); SUBPAL_L = f.subpal = list(f.subpal); SUBPAL_L[i] = R.randrange(64); wr(0x1600 + i, SUBPAL_L[i])
            for _ in range(20): i = R.randrange(256); f.hills = list(f.hills); f.hills[i] = R.randrange(65536); wr(0x1A00 + i, f.hills[i])
        for i in range(8):
            f.lights = list(f.lights); f.lights[i] = (R.randrange(cam[0] - 60, cam[0] + 220) if R.random() < .8 else R.randrange(-2048, 2048), R.randrange(cam[1] - 60, cam[1] + 160), R.choice([0, 0x8000, 0x8000]) | R.choice([0, 0, R.randrange(8)]) << 12 | R.randrange(3, 12) << 8 | R.choice([20, 40, 60, 100, 255]))
            for k in range(3): wr(0x14C0 + 4 * i + k, f.lights[i][k])
        for i in range(64):
            if n and R.random() < .6: continue
            e = [0] * 16; big = R.random() < .1; sc = R.random() < .1
            e[0] = (R.randrange(0, 160) if sc else cam[0] + R.randrange(-40, 200)) * 32 + R.randrange(32); e[1] = (R.randrange(0, 110) if sc else cam[1] + R.randrange(-10, 120)) * 32 + R.randrange(32)
            e[4] = (R.random() < .7) | R.choice([0, 0, 0x8000 if R.random() < .1 else 0]) | (0x2000 if sc else 0) | R.choice([0, 0x80]) | R.choice([0, 0, 0x100]) | R.choice([0, 0, 0, 0x400]) | R.choice([0, 0, 0, 0, 0x800]) | R.choice([0, 0, 0, 0, 0x1000]) | R.choice([0, 0, 0x4000])
            e[5] = (mp if R.random() < .9 else R.randrange(16)) | R.randrange(32) << 4 | R.randrange(4) << 9 | R.choice([0, 0x800])
            rect = e[4] & 0x1000; e[6] = R.randrange(64) if rect else R.randrange(9000); e[7] = (R.randrange(0, 40) << 8 if rect else (R.randrange(0, 8) if big else R.choice([1, 2, 3])) << 8 | R.randrange(16) << 11) | (R.randrange(0, 65) if big else R.randrange(8, 32))
            e[8] = R.randrange(65536); e[9] = R.randrange(65536); e[11] = R.randrange(65536); e[15] = R.choice([0, 0, R.randrange(65536), R.randrange(4, 20) << 11 | R.randrange(2048)]); f.ents[i] = [v & 65535 for v in e]
            for k in range(16): wr(0x1000 + 16 * i + k, e[k])
        cmd.append("X 5 0")
        for j, name in enumerate(("ca", "life", "part")):
            f.plots[name] = [(R.randrange(cam[0] - 30, cam[0] + 190), R.randrange(cam[1] - 20, cam[1] + 116), R.randrange(64)) for _ in range(R.choice([0, 1, 60]))]
            cmd += [f"X 4 {signed(j << 30 | (x & 4095) << 18 | (y & 4095) << 6 | c, 32)}" for x, y, c in f.plots[name]]
        f.tick = R.randrange(65536); cmd += [f"X 3 {f.tick}", "S"]; px = f.render()
        dx = cam[0] - old[0] if old else 99; dx = (dx + w * 4) % (w * 8) - w * 4 if wrap else dx; ok = old and abs(dx) <= 40 and abs(cam[1] - old[1]) <= 40; old = list(cam)
        want.append("H %d %d" % ((dx, (cam[1] - f_old) // 2) if ok else (0, 0))); f_old = cam[1]
        want += ["P " + "".join("%04x" % (px[2 * r][c][0] << 14 | px[2 * r][c][1] << 8 | px[2 * r + 1][c][0] << 6 | px[2 * r + 1][c][1]) for c in range(160)) for r in range(48)]
        for a in (0x1480, 0x1489, 0x1600 + R.randrange(512), 0x1A00 + R.randrange(256), 0x14C0 + R.randrange(8) * 4):
            v = cam[0] & 0xFFFF if a == 0x1480 else f.layers if a == 0x1489 else f.subpal[a - 0x1600] if 0x1600 <= a < 0x1800 else f.hills[a & 255] if a >= 0x1A00 else f.lights[(a - 0x14C0) // 4][0] & 0xFFFF; cmd.append(f"R {a:x} 1"); want.append("R %04x %04x" % (a, v))
    return cmd, want


def run(seed):
    cmd, want = scenario(seed); f = os.path.join(BASE, f"s{seed}.txt"); open(f, "w").write("\n".join(cmd) + "\n")
    out = subprocess.run([EXE, f"+script={f}"], cwd=BASE, capture_output=True, text=True, timeout=300).stdout; os.remove(f)
    if "FAIL" in out or "END" not in out: return f"seed {seed}: " + out[-300:], 0, 0
    got = re.findall(r"^[HPR] .*$", out, re.M); frame = -1
    for g, w in zip(got, want):
        if w[0] == "H": frame += 1; row = -1
        if w[0] == "P": row += 1
        if g != w:
            if w[0] != "P": return f"seed {seed} frame {frame}: {g}, expected {w}", 0, 0
            bad = [i for i in range(160) if g[2 + 4 * i:6 + 4 * i] != w[2 + 4 * i:6 + 4 * i]]; i = bad[0]
            return f"seed {seed} frame {frame} cell row {row}: {len(bad)} cells differ, first at column {i}: {g[2 + 4 * i:6 + 4 * i]} expected {w[2 + 4 * i:6 + 4 * i]} (level/colour top {int(w[2 + 4 * i:4 + 4 * i], 16) >> 6}/{int(w[2 + 4 * i:4 + 4 * i], 16) & 63})", 0, 0
    if len(got) != len(want): return f"seed {seed}: {len(got)} lines, expected {len(want)}", 0, 0
    return None, frame + 1, int(re.search(r"CLOCKS (\d+)", out).group(1))


if __name__ == "__main__":
    os.makedirs(MEM, exist_ok=True)
    nib = [hash((i, 7)) >> 5 & 15 for i in range(14336)]                          # spare bits of the picture memory: words across the banks
    for b in range(4): open(f"{MEM}/gfx_b{b}.mem", "w").write("\n".join("%x%08x" % (n, v) for n, v in zip(nib[4096 * b:], GFX[4096 * b:4096 * (b + 1)])) + "\n")
    open(f"{MEM}/spare.mem", "w").write("\n".join("%04x" % sum(nib[4096 * b + i] << 4 * b for b in range(4) if 4096 * b + i < 14336) for i in range(4096)) + "\n")
    open(f"{MEM}/vidtab.mem", "w").write("\n".join("%04x" % v for v in SUBPAL + HILLS + [0] * 256) + "\n"); open(f"{MEM}/world_b0.mem", "w").write("0\n" * 4096)
    with ProcessPoolExecutor(8) as ex: res = list(ex.map(run, range(16)))
    bad = [r[0] for r in res if r[0]]
    for e in bad: print("FAIL", e)
    if not bad: print(f"PASS {sum(r[1] for r in res)} frames equal to the model pixel by pixel, longest frame {max(r[2] for r in res)} clocks")
