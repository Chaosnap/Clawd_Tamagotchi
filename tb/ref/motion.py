"""Reference model of entity_engine: HARDWARE.md section 7 in Python, word for word what the RTL must do."""
SOLID, PLAT = 1, 2
ACTIVE, PHYS, GRAV, TILE, BOUNCE, STEP, FACE, FLIPX = (1 << i for i in range(8))
SENSE = 0x200
GROUND, LEFT, RIGHT, CEIL, WATER, LADDER = (1 << i for i in range(6))
LIM = 224


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class Map:
    def __init__(self, base, w, h, wrap, cells):
        self.base, self.w, self.h, self.wrap, self.cells = base, w, h, wrap, cells     # cells: list of h rows of words

    def cell(self, col, row):
        """map cell under a pixel, 0 outside"""
        tx, ty = col >> 3, row >> 3
        if ty < 0 or ty >= self.h:
            return 0
        if self.wrap:
            tx %= self.w
        elif tx < 0 or tx >= self.w:
            return 0
        return self.cells[ty][tx]

    def at(self, col, row):
        return self.cell(col, row) >> 14


class Regs:
    grav, vmax, fric, water, ladder = 9, 160, 3, (1023, 0), (1023, 0)


def probe_rows(py, hh):
    rows = list(range(py - 1, py - hh - 1, -8))
    return rows if rows[-1] == py - hh else rows + [py - hh]


def full_cols(px, hw):
    c = list(range(px - hw, px + hw, 8))
    return c if c[-1] == px + hw - 1 else c + [px + hw - 1]


def animate(e):
    actl, ast, nf = e[8], e[9], e[7] >> 11 & 15
    frame, timer, back, end = ast & 15, ast >> 4 & 31, ast >> 9 & 1, ast >> 15
    if actl & 0x80:
        e[8], e[9] = actl & ~0x80, 0
        return
    mode = actl >> 5 & 3
    if mode == 3:
        e[9] = actl >> 8 & 15
        return
    if timer < (actl & 31):
        e[9] = ast + 16
        return
    last = frame >= nf
    if mode == 0:
        frame = 0 if last else frame + 1
    elif mode == 1:
        frame, end = (nf, 1) if last else (frame + 1, end)
    elif nf == 0:
        frame = 0
    elif not back:
        frame, back = (nf - 1, 1) if last else (frame + 1, 0)
    else:
        frame, back = (1, 0) if frame == 0 else (frame - 1, 1)
    e[9] = (ast & 0x7C00) | end << 15 | back << 9 | frame


def move(e, m, r):
    f, old = e[4], e[11]
    x, y = s16(e[0]), s16(e[1])
    vx, vy = clamp(s16(e[2]), -255, 255), clamp(s16(e[3]), -255, LIM)
    hw, hh = max(1, e[10] & 63), max(1, e[10] >> 8 & 63)
    wet = 2 if old & WATER else 0
    if f & GRAV:
        vy = min(vy + (r.grav >> wet), r.vmax >> wet)
    c, under, py, nx, vx0 = 0, 0, y >> 5, x + vx, vx

    def side(right, px):
        nonlocal c, vx
        c |= RIGHT if right else LEFT
        vx = -(vx0 >> 1) if f & BOUNCE else 0
        return px << 5 | (31 if right else 0)
    if f & TILE:
        npx = nx >> 5
        if vx0:
            right = vx0 > 0
            col = npx + hw - 1 if right else npx - hw
            hits = [q for q in probe_rows(py, hh) if m.at(col, q) == SOLID]
            if hits:
                low = (py - 1) >> 3
                top = low * 8
                if f & STEP and old & GROUND and all(q >> 3 == low for q in hits) and all(m.at(q, top - hh) != SOLID for q in full_cols(npx, hw)):
                    y, py = top << 5, top
                else:
                    t = (col >> 3) * 8
                    nx = side(right, t - hw if right else t + 8 + hw)
        npx = nx >> 5
        if not m.wrap:
            if npx - hw < 0:
                nx = side(False, hw)
            elif npx + hw > 8 * m.w:
                nx = side(True, 8 * m.w - hw)
    x, npx = s16(nx), s16(nx) >> 5
    ny = clamp(y + vy, -32768, 0x7FE0)
    if f & TILE:
        npy, cols = ny >> 5, full_cols(npx, hw)
        if vy >= 0:
            top = (npy >> 3) * 8
            a = [m.at(q, npy) for q in cols]
            if SOLID in a or (PLAT in a and top >= py):
                ny = top << 5
                c |= GROUND
                vy = -(vy >> 1) if f & BOUNCE and vy > 32 else 0
        elif any(m.at(q, npy - hh) == SOLID for q in cols):
            ny = (((npy - hh) >> 3) * 8 + 8 + hh) << 5
            c |= CEIL
            vy = 0
    y = s16(ny)
    if f & TILE:
        mid = m.cell(x >> 5, (y >> 5) - (hh >> 1)) & 1023
        c |= WATER if r.water[0] <= mid <= r.water[1] else 0
        c |= LADDER if r.ladder[0] <= mid <= r.ladder[1] else 0
        under = m.cell(x >> 5, y >> 5) & 1023
    if c & GROUND and e[5] & 0x8000:
        vx = vx - r.fric if vx > r.fric else vx + r.fric if vx < -r.fric else 0
    if f & FACE and vx:
        e[4] = f & ~FLIPX | (FLIPX if vx < 0 else 0)
    e[0], e[1], e[2], e[3], e[11] = x & 0xFFFF, y & 0xFFFF, vx & 0xFFFF, vy & 0xFFFF, under << 6 | c


def tick(ents, maps, regs, freeze=False):
    for e in ents:
        if e[4] & ACTIVE:
            animate(e)
            if e[4] & PHYS and not freeze:
                move(e, maps[e[5] & 15], regs)


def overlaps(ents, maps):
    """64 masks: bit j of entry i"""
    out = []
    box = [(s16(e[0]) >> 5, s16(e[1]) >> 5, max(1, e[10] & 63), max(1, e[10] >> 8 & 63), e[5] & 15, e[4] & ACTIVE and e[4] & SENSE) for e in ents]
    for i, (xi, yi, wi, hi, mi, oi) in enumerate(box):
        mask = 0
        for j, (xj, yj, wj, hj, mj, oj) in enumerate(box):
            if i == j or not oi or not oj or mi != mj:
                continue
            d = xi - xj
            if maps[mi].wrap:
                w = maps[mi].w * 8
                d = (d + w // 2) % w - w // 2
            if abs(d) < wi + wj and yi - yj < hi and yj - yi < hj:
                mask |= 1 << j
        out.append(mask)
    return out


def solid_overlap(e, m):
    px, py, hw, hh = s16(e[0]) >> 5, s16(e[1]) >> 5, max(1, e[10] & 63), max(1, e[10] >> 8 & 63)
    return any(m.at(c, q) == SOLID for c in range(px - hw, px + hw) for q in range(py - hh, py))
