#!/usr/bin/env python3
"""tools/present.py on the simulated chip instead of the board: the same script, the same bytes, only the serial line is a pipe.

    python3 sim/show.py [--lag N] [SCENE ...]      runs these scenes (default: all), each after the other, and says what went wrong
    python3 sim/show.py --look                                   first steps only: prints what the script reads from the screen
    python3 sim/show.py --replay build/present.rec [SECONDS]     what happened on the real board, from the script's own record

Run sim/run.sh --lang zh -c "ticks 1" first, it builds the chip."""
import argparse
import gzip
import os
import struct
import subprocess
import sys
import time

os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path[:0] = ["tools", "tb/ref"]
sys.dont_write_bytecode = True
import pilot                                                   # noqa: E402
import present                                                 # noqa: E402
import terminal                                                # noqa: E402


class Chip:
    """the line to the chip: every swap() is one tick of the world; keys arrive `lag` ticks late, as through a real USB cable"""
    def __init__(self, lag=1):
        self.p = subprocess.Popen(["build/sim/Vclawd_core", "-"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.ticks, self.way, self.bytes = 0, [b""] * lag, 0

    def do(self, cmd):
        self.p.stdin.write(cmd + "\n")
        self.p.stdin.flush()
        out = []
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise SystemExit("the simulator ended")
            if line == ".\n":
                return out
            out.append(line.rstrip("\n"))

    def now(self):
        return float(self.ticks)

    def size(self):
        return 160, 50 + present.BELOW

    def typed(self):
        return b""

    def swap(self, out, end):
        self.way.append(out)
        got = b""
        for x in self.do("line 1 " + self.way.pop(0).hex()):
            if x.startswith("line"):
                got += bytes.fromhex(x[5:])
            else:
                print("   chip:", x, flush=True)
        self.ticks += 1
        self.bytes += len(got)
        return got


class Window:
    """what somebody in front of the window would see: a second, strict decoder, which knows nothing of the script's own"""
    def __init__(self, chip, name):
        self.term, self.shown, self.chip, self.name, self.n, self.next = terminal.Terminal(160, 50 + present.BELOW), 0, chip, name, 0, 0

    def put(self, data, own=False):
        t = self.term
        if own:                                                # what the script writes itself: colours and place of the board must be as before
            keep = t.x, t.y, t.fg, t.bg
            t.feed(data.replace(b"\x1b7", b"").replace(b"\x1b8", b"").replace(b"\x1b[1m", b"").replace(b"\x1b[22m", b""))
            t.x, t.y, t.fg, t.bg = keep
            return
        t.feed(data)
        self.shown += len(data)
        if self.chip.ticks >= self.next and data.endswith(b"\x1b[?2026l"):
            self.next = self.chip.ticks + 45
            self.shot(f"build/shots/show_{self.name}_{self.n:02}")
            self.n += 1

    def text(self, row):
        return "".join(c[0] for c in self.term.grid[row] if c[1]).strip()

    def shot(self, name):
        """for sim/shot.py: columns, rows, then for each cell what it is and two colours"""
        def number(c):
            return c[0] << 16 | c[1] << 8 | c[2] if isinstance(c, tuple) and len(c) == 3 else 0
        out = struct.pack("<HH", self.term.cols, self.term.rows)
        for r in range(self.term.rows):
            for c in range(self.term.cols):
                v = self.term.look(r, c)
                kind = ("pixels", "text", "half").index(v[0])
                a, b = (number(v[-2]), number(v[-1])) if kind < 2 else (0, 0)
                out += struct.pack("<III", kind << 24 | (ord(v[1]) if kind == 1 else 0), a, b)
        with open(name + ".png.scr", "wb") as f:
            f.write(out)
        subprocess.run([sys.executable, "sim/shot.py", "shot", name + ".png", "4"], check=False)


def scenes(names, lag, tag, at=None, day=None):
    chip = Chip(lag)
    window = Window(chip, tag)
    show = present.Show(chip, window)
    t = time.time()

    def note(s):
        print(f"[{chip.ticks:5} {time.time() - t:4.0f}s] {s}: here={show.here()} game={show.game()} panel={show.panel()} hint={show.hint()!r} x={show.x:.0f} clock={show.clock()} below={window.text(51)!r}", flush=True)
    show.note = note
    tick, left = show.tick, [150]

    def patient():                                             # the last picture stays until somebody presses a key: here that is after five seconds
        tick()
        left[0] -= show.waits
        show.go = show.go or left[0] < 0
    show.tick = patient
    chip.record = None
    show.out = b"\r"
    try:
        show.prepare()
        note("ready")
        if day:
            chip.do(f"poke day {day}")
        if at:                                                 # not on foot, to save time
            for cmd in (f"poke go_x {at[1]}", "poke go_y 80", f"poke go_m {at[0] + 1}"):
                chip.do(cmd)
            show.wait(60)
            show.x, show.sure = float(at[1]), True
        show.perform(names)
    except pilot.Lost as err:
        show.failed.append(("start", str(err)))
    except KeyboardInterrupt:
        pass
    note("done")
    print("PASS" if not show.failed else f"FAILED {show.failed}", " ".join(names), f"{chip.ticks} ticks, {chip.bytes / max(1, chip.ticks) * 30 / 1000:.0f} KB/s", flush=True)
    return not show.failed


def replay(path, seconds):
    """walks through a record of the real board: the notes of the script and what the screen said at that moment, or the picture after some seconds"""
    p, first, down, up = pilot.Pilot(type("Past", (), {"now": lambda self: 0.0})()), None, 0, 0
    p.eyes.told = p.size
    with gzip.open(path, "rb") as f:
        while True:
            try:
                head = f.read(13)
                now, kind, n = struct.unpack("<dcI", head)
                data = f.read(n)
            except (EOFError, struct.error):
                break
            first = now if first is None else first
            at = (now - first) / 30
            if kind == b"<":
                p.eyes.feed(data)
                down += n
            elif kind == b">":
                up += n
                size = data.rfind(b"\x1b[8;")
                if size >= 0:
                    rows, cols = data[size + 4:data.index(b"t", size)].split(b";")
                    p.eyes.told = int(cols), int(rows)
            else:
                print(f"{at:7.1f} s  {data.decode()}   here={p.here()} game={p.game()} panel={p.panel()} hint={p.hint()!r}")
                for r in (48, 49):
                    print("            |" + p.eyes.text(r).rstrip())
            if seconds is not None and at >= seconds:
                break
    if seconds is not None:
        for r in range(50):
            print(p.eyes.text(r).rstrip())
    print(f"{at:.0f} s, {down / 1000:.0f} KB from the board, {up / 1000:.1f} KB to it, {p.eyes.frames} pictures")


def look(lag):
    """what the script reads in the first places"""
    c = Chip(lag)
    p = pilot.Pilot(c)
    t = time.time()

    def say(what):
        e = p.eyes
        print(f"[{c.ticks:5} {time.time() - t:4.0f}s] {what}: here={p.here()} game={p.game()} panel={p.panel()} hint={p.hint()!r} busy={p.busy()} title={p.title()} dark={p.dark()} clock={p.clock()} x={p.x:.0f} frames={e.frames}", flush=True)
        for r in (48, 49):
            print("       |" + e.text(r).rstrip() + "|", flush=True)
    p.out = b"\r"
    say("seen " + str(p.until(lambda: p.eyes.frames > 0, 60)))
    say("title " + str(p.until(p.title, 200)))
    print("       row 20 paper", p.eyes.paper(20, 13), "row 48", p.eyes.grid[p.eyes.oy + 48][:4], flush=True)
    p.enter()
    say("inside")
    p.calm()
    say("calm")
    for place, what, begun in ((pilot.ROOM, "read", p.busy), (pilot.STUDIO, "write code", p.busy), (pilot.STUDIO, "arcade", lambda: p.panel() == "list")):
        try:
            p.do(place, what, begun)
            say(what)
            if p.panel() == "list":
                print("       list", [p.entry(k) for k in range(5)], "cursor", p.cursor(), "px", p.px, flush=True)
                p.move("down")
                print("       list", [p.entry(k) for k in range(5)], "cursor", p.cursor(), flush=True)
                p.back()
            p.through(700)
            say("after " + what)
        except pilot.Lost as err:
            say(f"LOST {err}")
            p.calm()
    p.menu()
    say("menu")
    print("       list", [p.entry(k) for k in range(5)], "cursor", p.cursor(), "px", p.px, flush=True)
    p.back()
    p.to_title()
    say("title again")


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("scene", nargs="*")
    a.add_argument("--lag", type=int, default=1)
    a.add_argument("--look", action="store_true")
    a.add_argument("--replay", metavar="FILE")
    a.add_argument("--at", nargs=2, type=int, metavar=("PLACE", "X"), help="puts him there first")
    a.add_argument("--day", type=int, help="the day it is: another cave, other weather")
    a.add_argument("--tag", default="all", help="name of the pictures in build/shots")
    a = a.parse_args()
    if a.replay:
        replay(a.replay, float(a.scene[0]) if a.scene else None)
    elif a.look:
        look(a.lag)
    else:
        sys.exit(not scenes(a.scene or tuple(present.SCENES), a.lag, a.tag, a.at, a.day))
