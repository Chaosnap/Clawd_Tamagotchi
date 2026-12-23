#!/usr/bin/env python3
"""Circuit Puzzle: deals boards of every level on the instruction-set simulator, solves them like a player who sees only the board
(all wires must fit together, then the switches are tried), and lets the game's own electricity confirm that every lamp is lit."""
import itertools, os, random, sys, tempfile
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
from iss import Machine
from pinch import Compiler
WIRE, LAMP, SWITCH, BATTERY, AND, OR, XOR, BORDER = range(8)
STEP, CB, N = (-11, 1, 11, -1), 0x2000 + 320 + 1000, 77
MAIN = """include "play/circuit.pin";
var t_go, t_lv;
func main() { var i; while (1) { wait(1); if (t_go == 1) { deal(t_lv); t_go = 0; } if (t_go == 2) { for (i = 0; i < 70; i++) current(); t_go = 0; } } }
"""


class Board(Machine):
    rng = random.Random(1)

    def read(self, a):
        return self.rng.getrandbits(16) if a == 0x1417 else super().read(a)


def turn(a, n):
    return (a << n | a >> 4 - n) & 15


def fit(cells):
    """turns every piece so that each arm meets an arm; returns the arms of all cells"""
    kind = [c >> 4 & 7 for c in cells]
    arms = [{turn(c & 15, n) for n in range(4)} if k in (WIRE, LAMP) else {0} if k == BORDER else {c & 15} if k < AND else {7} for c, k in zip(cells, kind)]      # gates: up, right, down
    todo = list(range(N))

    def narrow(arms, todo):
        while todo:
            i = todo.pop()
            for d in range(4):
                j = i + STEP[d]
                if not 0 <= j < N or kind[i] == BORDER and kind[j] == BORDER:
                    continue
                may = {a >> d & 1 for a in arms[i]}
                left = {a for a in arms[j] if a >> (d ^ 2) & 1 in may}
                if not left:
                    return False
                if left != arms[j]:
                    arms[j] = left
                    todo.append(j)
        return True

    def search(arms):
        i = min((i for i in range(N) if len(arms[i]) > 1), key=lambda i: len(arms[i]), default=None)
        if i is None:
            return [min(a) for a in arms]
        for a in sorted(arms[i]):
            trial = [set(x) for x in arms]
            trial[i] = {a}
            if narrow(trial, [i]):
                r = search(trial)
                if r:
                    return r
        return None
    return search(arms) if narrow(arms, todo) else None


def light(cells, arms, on):
    """which cells have current when the switches in `on` are on"""
    kind, lit = [c >> 4 & 7 for c in cells], set()
    for _ in range(9):                                        # gates follow each other
        new, todo = set(), [i for i in range(N) if kind[i] == BATTERY or i in on]
        for i in range(N):
            if kind[i] in (AND, OR, XOR):
                a, b = i - 11 in lit, i + 11 in lit
                if (a and b if kind[i] == AND else a or b if kind[i] == OR else a != b) != bool(cells[i] & 0x80):
                    todo.append(i)
        while todo:
            i = todo.pop()
            if i in new:
                continue
            new.add(i)
            for d in (1,) if kind[i] >= AND else range(4):
                j = i + STEP[d]
                if arms[i] >> d & 1 and kind[j] in (WIRE, LAMP) and arms[j] >> (d ^ 2) & 1:
                    todo.append(j)
        lit = new
    return lit


def play(job):
    code, data, spare, words, at, level, seed = job
    m = Board(code, [0] * words + data[words:], spare)
    m.rng = random.Random(seed)
    m.run_until_idle()
    m.tick()
    m.mem[at["t_lv"]], m.mem[at["t_go"]] = level, 1
    for _ in range(3):
        m.tick()
    cells = m.mem[CB:CB + N]
    kind = [c >> 4 & 7 for c in cells]
    name = f"level {level} seed {seed}"
    want = min(level // 3, 3)
    if m.mem[at["t_go"]] or sum(k in (AND, OR, XOR) for k in kind) != want or kind.count(SWITCH) != (want + 1 if want else 0) or kind.count(BATTERY) != (not want) or kind.count(LAMP) < 2:
        return f"{name}: odd parts {kind}", 0, 0, 0
    arms = fit(cells)
    if not arms:
        return f"{name}: the wires do not fit together", 0, 0, 0
    lamps, switches = {i for i in range(N) if kind[i] == LAMP}, [i for i in range(N) if kind[i] == SWITCH]
    ways = [on for n in range(len(switches) + 1) for on in itertools.combinations(switches, n) if lamps <= light(cells, arms, on)]
    if not ways:
        return f"{name}: no position of the switches lights all lamps", 0, 0, 0
    start = m.mem[at["z_dark"]]
    for i in range(N):
        if kind[i] in (WIRE, LAMP):
            m.mem[CB + i] = cells[i] & 0xFFF0 | arms[i]
        elif kind[i] == SWITCH:
            m.mem[CB + i] = cells[i] & 0xFF7F | (i in ways[0]) << 7
    m.mem[at["t_go"]] = 2
    m.tick()
    m.tick()
    if m.mem[at["z_dark"]] or m.mem[at["t_go"]]:
        return f"{name}: {m.mem[at['z_dark']]} lamps stay dark in the game", 0, 0, 0
    turns = sum(min(n for n in range(4) if turn(cells[i] & 15, n) == arms[i]) for i in range(N) if kind[i] in (WIRE, LAMP))
    return None, len(lamps), turns, len(ways) == 1 and want > 0


if __name__ == "__main__":
    with tempfile.NamedTemporaryFile("w", suffix=".pin", dir=os.path.join(HERE, "..", "game"), prefix="tmp_circuit_", delete=False) as f:
        f.write(MAIN)
    try:
        c = Compiler(os.path.join(HERE, "..", "game"), 0, compact=False)
        c.code_words = 32768
        c.compile(os.path.basename(f.name))
    finally:
        os.remove(f.name)
    at = {n: c.sym[n]["base"] for n in ("t_go", "t_lv", "z_dark")}
    jobs = [(c.code, c.data, c.spare, c.data_words, at, lv, seed) for lv in list(range(13)) + [15, 20, 30] for seed in range(int(sys.argv[1]) if len(sys.argv) > 1 else 6)]
    with Pool(8) as p:
        res = p.map(play, jobs, 1)
    bad = [r[0] for r in res if r[0]]
    for b in bad:
        print("FAIL", b)
    if not bad:
        print(f"PASS {len(res)} boards solved, {min(r[1] for r in res)} to {max(r[1] for r in res)} lamps, {min(r[2] for r in res)} to {max(r[2] for r in res)} quarter turns, {sum(r[3] for r in res)} boards with a single position of the switches")
    sys.exit(bool(bad))
