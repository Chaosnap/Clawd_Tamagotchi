"""Solves the boards of the Circuit Puzzle like a player who sees only the board: all wires must fit together, then the switches are tried.

A board is a list of 11 x 7 cells with an empty border, each cell a word as in game/play/circuit.pin: arms b0 up, b1 right, b2 down, b3 left; b4..6 what
it is; b7 switched on, or a gate with a ring, which turns its answer round."""
import itertools

WIRE, LAMP, SWITCH, BATTERY, AND, OR, XOR, BORDER = range(8)
STEP, N = (-11, 1, 11, -1), 77


def turn(a, n):
    return (a << n | a >> 4 - n) & 15


def fits(cells):
    """all ways to turn the pieces so that each arm meets an arm; yields the arms of all cells"""
    kind = [c >> 4 & 7 for c in cells]
    arms = [{turn(c & 15, n) for n in range(4)} if k in (WIRE, LAMP) else {0} if k == BORDER else {c & 15} if k < AND else {7} for c, k in zip(cells, kind)]      # gates: up, right, down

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
            yield [min(a) for a in arms]
            return
        for a in sorted(arms[i]):
            trial = [set(x) for x in arms]
            trial[i] = {a}
            if narrow(trial, [i]):
                yield from search(trial)
    if narrow(arms, list(range(N))):
        yield from search(arms)


def flow(cells, arms, on, lit):
    """where the current gets to if the gates see the cells in `lit` alight"""
    kind = [c >> 4 & 7 for c in cells]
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
    return new


def light(cells, arms, on):
    """which cells have current when the switches in `on` are on; none if it never comes to rest (a gate with a ring that feeds itself)"""
    lit = set()
    for _ in range(9):                                        # gates follow each other
        new = flow(cells, arms, on, lit)
        if new == lit:
            return lit
        lit = new
    return set()


def solve(cells):
    """what a player finds who sees only the board: how the pieces fit together, and which switches light every lamp; (arms, ways), or (None, []) if the
    wires cannot fit, or (arms, []) if no position of the switches does it"""
    kind, arms, first = [c >> 4 & 7 for c in cells], None, None
    lamps, switches = {i for i in range(N) if kind[i] == LAMP}, [i for i in range(N) if kind[i] == SWITCH]
    for k, arms in enumerate(fits(cells)):
        first = first or arms
        ways = [on for n in range(len(switches) + 1) for on in itertools.combinations(switches, n) if lamps <= light(cells, arms, on)]
        if ways or k > 200:
            return arms, ways
    return first, []
