#!/usr/bin/env python3
"""Circuit Puzzle: deals boards of every level on the instruction-set simulator, solves them like a player who sees only the board
(all wires must fit together, then the switches are tried), and lets the game's own electricity confirm that every lamp is lit."""
import os, random, sys, tempfile
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
from iss import Fault, Machine
from pinch import Compiler
from wires import AND, BATTERY, LAMP, N, OR, SWITCH, WIRE, XOR, solve, turn
CB = 0x2000 + 320 + 1000                                      # where the game keeps its board
MAIN = """include "play/circuit.pin";
var t_go, t_lv;
func main() { while (1) { wait(1); if (t_go == 1) { deal(t_lv); t_go = 0; } if (t_go == 2) { current(); current(); } } }
"""
TICK = 83333                                                  # instructions of one thread in a tick


def play(job):
    try:
        return trial(job)
    except Fault as e:
        return f"level {job[5]} seed {job[6]}: {e}", 0, 0, 0


def trial(job):
    code, data, spare, words, at, level, seed = job
    m = Machine(code, [0] * words + data[words:], spare)
    m.seed = random.Random(level * 1000 + seed).getrandbits(32) | 1
    m.run_until_idle()
    m.tick()
    m.mem[at["t_lv"]], m.mem[at["t_go"]] = level, 1
    for _ in range(3):
        m.tick()
    cells = m.mem[CB:CB + N]
    kind = [c >> 4 & 7 for c in cells]
    name = f"level {level} seed {seed}"
    want = min(level // 3, 3)
    if m.mem[at["t_go"]] or sum(k in (AND, OR, XOR) for k in kind) != want or kind.count(SWITCH) != (want + 1 if want else 0) or kind.count(BATTERY) != (not want) or not kind.count(LAMP):
        return f"{name}: odd parts {kind}", 0, 0, 0
    arms, ways = solve(cells)
    if not arms:
        return f"{name}: the wires do not fit together", 0, 0, 0
    lamps = [i for i in range(N) if kind[i] == LAMP]
    if not ways:
        return f"{name}: no position of the switches lights all lamps", 0, 0, 0
    busy = 0

    def settle(on, ticks):
        """these switches are on: how many ticks until all lamps are lit for good, as in the game; 999 if they never are"""
        nonlocal busy
        for i in range(N):
            if kind[i] in (WIRE, LAMP):
                m.mem[CB + i] = cells[i] & 0xFFF0 | arms[i]
            elif kind[i] == SWITCH:
                m.mem[CB + i] = cells[i] & 0xFF7F | (i in on) << 7
        m.mem[at["t_go"]], last = 2, 0
        for n in range(1, ticks + 1):
            before = m.th[0].count
            m.tick()
            busy = max(busy, m.th[0].count - before)
            if m.mem[at["z_dark"]]:
                last = n
            elif n - last >= 14:
                return last
        return 999
    slow = 0
    for wrong in ([], [i for i in range(N) if kind[i] == SWITCH]):     # from all off and from all on
        settle(wrong, 35)
        slow = max(slow, settle(ways[0], 60))
    if slow > 30:                                             # one second
        return f"{name}: {slow} ticks until all lamps are lit", 0, 0, 0
    if busy > 2 * TICK:
        return f"{name}: the current needs {busy} instructions in a tick", 0, 0, 0
    turns = sum(min(n for n in range(4) if turn(cells[i] & 15, n) == arms[i]) for i in range(N) if kind[i] in (WIRE, LAMP))
    return None, len(lamps), turns, len(ways) == 1 and want > 0, slow, busy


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
        print(f"PASS {len(res)} boards solved, {min(r[1] for r in res)} to {max(r[1] for r in res)} lamps, {min(r[2] for r in res)} to {max(r[2] for r in res)} quarter turns, {sum(r[3] for r in res)} boards with a single position of the switches, at most {max(r[4] for r in res)} ticks until the lamps are lit and {max(r[5] for r in res)} instructions in a tick")
    sys.exit(bool(bad))
