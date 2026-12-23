#!/usr/bin/env python3
"""term_engine against tb/ref/terminal.py: a terminal eats the bytes and must show the right picture after every frame,
through scrolling, windows, wide glyphs, palette changes, resizing, lost connections and broken frames."""
import os, random, re, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "ref"))
from terminal import DEFAULT, Terminal, picture
EXE = os.path.abspath(sys.argv[1]); BASE = os.path.join(os.path.dirname(EXE), "runs"); MEM = os.path.join(BASE, "mem")
RP = random.Random(7); POINTS = [RP.choice([0xB0, 0xB7, 0x2190, 0x2665, 0x266A, 0x2502, 0x2713]) for _ in range(128)] + [0x4E00 + RP.randrange(20000) for _ in range(896)]
SIZES = [(160, 50), (160, 50), (200, 60), (161, 51), (80, 24), (130, 49), (159, 48), (300, 90), (163, 50), (160, 80)]


def world(R, w=420, h=300):
    """something like a landscape: blocks, stripes, single pixels"""
    base = [R.randrange(256) for _ in range(6)]; few = [R.choice([192 + R.randrange(16), 192 + R.randrange(64), R.randrange(256)]) for _ in range(12)]
    a = [[base[(x // 53 + y // 40 * 3) % 6] for x in range(w)] for y in range(h)]
    for _ in range(160):
        x, y, bw, bh, c = R.randrange(w), R.randrange(h), R.choice([1, 2, 5, 16, 30]), R.choice([1, 2, 4, 9]), R.choice(few)
        for yy in range(y, min(h, y + bh)):
            for xx in range(x, min(w, x + bw)): a[yy][xx] = c
    return a


class Scene:
    """writes the commands for the simulator and remembers what the terminal must look like after each of them"""
    def __init__(s, seed):
        s.R = random.Random(seed); s.cmd = []; s.checks = []; s.W = world(s.R); s.cx, s.cy = 120, 90
        s.bb = [[None] * 160 for _ in range(48)]; s.windows = [None] * 6; s.text = [0] * 2048; s.styles = [0] * 16; s.pal = [None] * 256
        s.size = (160, 50); s.direct = 0; s.boxes = []; s.regs = {}
        for i in range(256): s.colour(i, s.R.randrange(1 << 24))
        for i in range(16): s.style(i, s.R.randrange(65536))
        s.x(18, 1); s.x(20, 1); s.checks.append(("open",))
    def x(s, n, v): s.cmd.append(f"X {n} {v}")
    def colour(s, i, v): s.pal[i] = v; s.x(11, i); s.x(12, v)
    def style(s, i, v): s.styles[i] = v; s.write(0x19D0 + i, v)
    def write(s, a, v): s.cmd.append(f"W {a:x} {v & 65535:x}"); s.regs[a] = v & 65535
    def put(s, a, v): s.text[a & 2047] = v; s.write(0x2000 + (a & 2047), v)
    def window(s, i, w):
        s.windows[i] = w; a = 0x19A0 + 8 * i
        if w:
            for k, v in zip((1, 2, 3, 4, 5), w): s.write(a + k, v)
        s.write(a, 1 if w else 0)
    def view(s):
        for r in range(48):
            for c in range(160):
                v = (s.W[s.cy + 2 * r][s.cx + c], s.W[s.cy + 2 * r + 1][s.cx + c])
                for x, y, w, h, k in s.boxes:
                    if x <= c < x + w: v = (k if y <= 2 * r < y + h else v[0], k if y <= 2 * r + 1 < y + h else v[1])
                if v != s.bb[r][c]: s.bb[r][c] = v; s.x(10, r * 160 + c << 16 | v[0] << 8 | v[1])
    def frame(s, dx=0, dy=0, tag="frame"):
        s.cx += dx; s.cy += 2 * dy; s.x(13, dx & 511); s.x(14, dy & 127); s.view(); s.cmd.append("S")
        last = min(159, s.size[0] - 1 - max(0, (s.size[0] - 160) // 2))
        s.checks.append((tag, picture(s.bb, s.windows, s.text, s.styles, POINTS, last), list(s.pal), s.size, dx, dy))


def story(seed, frames=45):
    s = Scene(seed); R = s.R; force = True
    for n in range(frames):
        q = R.random()
        if q < .07 and n:                                         # the window changes its size
            s.size = R.choice(SIZES); s.x(15, s.size[0]); s.x(16, s.size[1]); s.x(20, 1); s.checks.append(("resize", s.size))
        elif q < .10: s.x(20, 2); s.checks.append(("close",)); s.cmd.append("S"); s.checks.append(("silent",)); s.x(18, 1); s.x(20, 1); s.checks.append(("open",))
        elif q < .13: s.x(20, 0); s.checks.append(("silent",))
        elif q < .17: s.x(20, 3); s.checks.append(("beat",))
        elif q < .20: s.direct ^= 1; s.x(17, s.direct)
        if R.random() < .15: s.x(21, R.choice([0, 0, 1, 6]))
        dx = dy = 0
        if R.random() < .5:
            dx = R.choice([0, 1, 1, -1, 2, -3, 5, -40, 40]); dy = R.choice([0, 0, 0, 1, -1, 2, -20, 20])
            if not 0 <= s.cx + dx <= 250: dx = 0
            if not 0 <= s.cy + 2 * dy <= 190: dy = 0
        for _ in range(R.choice([0, 0, 1, 2])):
            w = (R.randrange(-9, 170), R.randrange(-4, 52), R.randrange(1, 70), R.randrange(1, 14), R.randrange(2048)); s.window(R.randrange(6), None if R.random() < .35 else w)
        for _ in range(R.choice([0, 0, 6, 80])):
            a = R.randrange(2048); k = R.random()
            if k < .15: s.put(a, 0)
            elif k < .55: s.put(a, R.randrange(16) << 12 | R.randrange(32, 127))
            elif k < .65: s.put(a, R.randrange(16) << 12 | R.randrange(128, 256))
            elif k < .70: s.put(a, R.randrange(16) << 12 | R.choice([0xFFF, R.randrange(256, 1152)]))
            else: st = R.randrange(16) << 12; s.put(a, st | R.randrange(256, 1152)); s.put(a + 1, st | 0xFFF)
        if R.random() < .2: s.style(R.randrange(16), R.randrange(65536))
        for _ in range(R.choice([0, 0, 0, 3, 40])): i = R.randrange(256); s.colour(i, R.randrange(1 << 24) if R.random() < .5 else s.pal[i] ^ (R.randrange(4) << R.choice([0, 8, 16])))
        s.boxes = [(b[0] + R.randrange(-2, 3), b[1] + R.randrange(-2, 3), *b[2:]) for b in s.boxes] if len(s.boxes) > 2 else s.boxes + [(R.randrange(150), R.randrange(90), R.randrange(1, 14), R.randrange(1, 14), R.randrange(192, 256))]
        q = R.random()
        if q < .06: s.x(22, R.randrange(30, 60000) << 4 | 3); s.frame(dx, dy, "frame+")    # asked in the middle of a frame
        elif q < .12: s.x(20, 0); s.checks.append(("silent",)); s.x(22, R.randrange(3000, 60000) << 4 | 1); s.frame(dx, dy, "broken")
        elif q < .15: s.x(22, R.randrange(3000, 30000) << 4 | 2); s.frame(dx, dy, "closed"); s.x(18, 1); s.x(20, 1); s.checks.append(("open",))
        else: s.frame(dx, dy)
    return s


def judge(t, check, flavour):
    _, pic, pal, (cols, rows), dx, dy = check; ox, oy = max(0, (cols - 160) // 2), max(0, (rows - 50) // 2)
    rgb = [(v >> 16, v >> 8 & 255, v & 255) for v in pal]; bad = []
    near = lambda shown, n: len(shown) == 3 and all(abs(a - b) < 2 for a, b in zip(shown, rgb[n]))
    for r in range(rows):
        for c in range(cols):
            got = t.look(r, c); R, C = r - oy, c - ox
            if 0 <= R < 50 and 0 <= C < 160:
                want = pic[R][C]; ok = got[0] == want[0] and (got[0] == "half" or (near(got[1], want[1]) and near(got[2], want[2])) if got[0] != "text" else got[1] == want[1] and near(got[2], want[2]) and near(got[3], want[3]))
            else: want = "margin"; ok = got == ("pixels", DEFAULT, DEFAULT)
            if not ok: bad.append((R, C, got, want))
    return f"{len(bad)} wrong cells after a move by {dx},{dy} on {cols}x{rows}, the first: {bad[0]}" if bad else None


def play(s, name):
    """runs the simulator, feeds both kinds of terminals and compares; returns (error, bytes per frame, clocks)"""
    f = os.path.join(BASE, name + ".txt"); open(f, "w").write("\n".join(s.cmd + [f"R {a:x} 1" for a in s.regs]) + "\n")
    out = subprocess.run([EXE, f"+script={f}"], cwd=BASE, capture_output=True, text=True, timeout=500).stdout; os.remove(f)
    if "FAIL" in out or "END" not in out: return f"{name}: " + out[-300:], []
    lines = re.findall(r"^T (\d+) (\d+) (\d+) ([0-9a-f]*)$", out, re.M)
    if len(lines) != len(s.checks): return f"{name}: {len(lines)} answers, expected {len(s.checks)}", []
    got = dict(re.findall(r"^R (\w+) (\w+)$", out, re.M))
    for a, v in s.regs.items():
        if int(got["%04x" % a], 16) != v: return f"{name}: register {a:04x} is {got['%04x' % a]}, expected {v:04x}", []
    terms = {k: Terminal(160, 50, k) for k in ("kitty", "xterm")}; sizes = []
    for n, (check, (done, cells, clocks, hexa)) in enumerate(zip(s.checks, lines)):
        data = bytes.fromhex(hexa); kind = check[0]; where = f"{name} step {n} ({kind})"
        for k, t in terms.items():
            if kind == "resize":
                u = Terminal(*check[1], k); u.modes, u.keyboard, u.palette, u.fg, u.bg = t.modes, t.keyboard, t.palette, t.fg, t.bg; terms[k] = t = u
                for row in t.grid: row[0] = ["#", 1, 1, 2]        # rubbish left over
            t.asked = []
            try: t.feed(data)
            except (AssertionError, ValueError) as e: return f"{where}, {k}: {type(e).__name__} {e}", []
            if t.buf: return f"{where}: ends within a sequence", []
            if t.modes.get(2026): return f"{where}: frame left open", []
            if kind in ("frame", "frame+"):
                e = judge(t, check, k)
                if e: return f"{where}, {k}: {e}", []
                if (kind == "frame+") != (t.asked == ["size", "alive"]): return f"{where}: asked {t.asked}", []
            if kind in ("close", "closed") and not t.like_new(): return f"{where}: terminal not restored: {t.modes} {t.keyboard}", []
            if kind in ("open", "resize", "broken") and (t.asked != ["keyboard"] or t.keyboard != 11 or t.modes.get(7) or t.modes.get(25) or not t.modes.get(1049)): return f"{where}: not opened: {t.asked} {t.modes}", []
            if kind == "beat" and (t.asked != ["size", "alive"] or len(data) != 9): return f"{where}: heartbeat {data}", []
            if kind == "silent" and data: return f"{where}: says {data[:40]}", []
        if kind == "frame":
            sizes.append((len(data), int(cells), int(clocks)))
            if (len(data) > 0) != (int(done) == 1): return f"{where}: {done} frames counted, {len(data)} bytes", []
    return None, sizes


def measure():
    """what typical pictures cost; the world is drawn like a landscape"""
    s = Scene(1000); R = s.R
    s.W = [[208 + (x // 16 + y // 32) % 5 if y > 170 else 240 + (y // 24) % 5 if (x // 7 * 5 + y // 6 * 3) % 11 else 217 + x // 7 % 3 for x in range(420)] for y in range(300)]
    s.frame(); parts = [1]
    for kind, n in (("still", 40), ("walk", 20), ("scroll", 20), ("scroll back", 20), ("fade", 6)):
        for i in range(n):
            if kind == "walk": s.boxes = [(40 + i, 60, 12, 8, 205), (42 + i, 68, 2, 2, 203), (46 + i, 68, 2, 2, 203), (43 + i, 62, 1, 2, 192)]
            if kind == "fade":
                for k in range(256): s.colour(k, R.randrange(1 << 24))
            s.frame(1 if kind == "scroll" else -1 if kind == "scroll back" else 0)
        parts.append(n)
    e, z = play(s, "measure")
    if e: return e, ""
    out = []
    for name, n in zip(("full picture", "nothing changes", "crab walks", "scroll right", "scroll left", "all 256 colours"), parts):
        q = z[:n]; z = z[n:]; out.append("%s %d bytes %d clocks" % (name, sum(a for a, _, _ in q) / n, sum(c for _, _, c in q) / n))
    return None, "; ".join(out)


def run(seed):
    if seed < 0: return measure()
    e, z = play(story(seed), f"s{seed}"); return e, len(z)


if __name__ == "__main__":
    os.makedirs(MEM, exist_ok=True); open(os.path.join(MEM, "cptable.mem"), "w").write("\n".join("%04x" % v for v in POINTS) + "\n")
    with ProcessPoolExecutor(6) as ex: res = list(ex.map(run, [-1] + list(range(40))))
    for e, _ in res:
        if e: print("FAIL", e)
    if not any(e for e, _ in res): print("measured:", res[0][1]); print(f"PASS {sum(n for _, n in res[1:])} frames look right on both kinds of terminals; {res[0][1]}")
