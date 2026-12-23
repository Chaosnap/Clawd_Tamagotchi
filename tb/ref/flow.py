"""Reference model of path_engine (HARDWARE.md section 11): one flow field, 32 rows of 32 words."""
from collections import deque
from motion import SOLID, PLAT

LEFT, RIGHT, UP, DOWN, HERE = 1, 2, 3, 4, 5


def field(m, target, origin, mode, ladder=(1023, 0)):
    ox, oy = origin

    def cell(x, y):
        """tile word of a window cell, None outside the map"""
        tx, ty = ox + x, oy + y
        if ty >= m.h or (not m.wrap and tx >= m.w):
            return None
        return m.cells[ty][tx % m.w]

    def holds(x, y):
        c = cell(x, y)
        return c is not None and c >> 14 in (SOLID, PLAT)

    def is_open(x, y):
        c = cell(x, y)
        if c is None:
            return False
        if mode & 2:
            return mode == 2 or (c >> 14 != SOLID and (ladder[0] <= c & 1023 <= ladder[1] or holds(x, y + 1) or holds(x, y + 2)))
        return c >> 14 != SOLID and (mode == 0 or ladder[0] <= c & 1023 <= ladder[1] or holds(x, y + 1) or holds(x, y + 2))

    out = [[0] * 32 for _ in range(32)]
    tx, ty = target[0] - ox, target[1] - oy
    if m.wrap:
        tx %= m.w
    if not (0 <= tx < 32 and 0 <= ty < 32):
        return out
    out[ty][tx] = HERE
    q, seen = deque([(tx, ty, 0)]), {(tx, ty)}
    while q:
        x, y, d = q.popleft()
        for dx, dy, back in ((-1, 0, RIGHT), (1, 0, LEFT), (0, -1, DOWN), (0, 1, UP)):
            n = (x + dx, y + dy)
            if 0 <= n[0] < 32 and 0 <= n[1] < 32 and n not in seen and is_open(*n):
                seen.add(n)
                out[n[1]][n[0]] = min(63, d + 1) << 3 | back
                q.append((*n, min(63, d + 1)))
    return out
