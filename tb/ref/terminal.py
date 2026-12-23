"""A terminal: the part of kitty and xterm that CLAWD.OS relies on, and the picture that term_engine has to produce.

Terminal(cols, rows, flavour) eats bytes with feed(); look(row, col) says what can be seen there.
Sequences that the FPGA should not send raise an error. `picture()` says what should be seen."""

FULL, UPPER, LOWER = "\u2588", "\u2580", "\u2584"
DEFAULT = "default"
SANE = {7: True, 25: True}                          # private modes before we come


class Terminal:
    def __init__(s, cols=160, rows=50, flavour="kitty"):
        s.cols, s.rows, s.flavour = cols, rows, flavour
        s.fg = s.bg = DEFAULT; s.modes = dict(SANE); s.keyboard = 0; s.palette = {}; s.title = ""
        s.main = s.grid = s.blank_screen(); s.x = s.y = 0; s.top, s.bottom = 0, rows - 1
        s.last = None; s.buf = b""; s.asked = []; s.frames = 0; s.bytes = 0; s.stats = {}

    # ---- cells are [character, width (0 = right half), foreground, background]
    def blank(s, bg=DEFAULT): return [" ", 1, DEFAULT, bg]
    def blank_screen(s): return [[s.blank() for _ in range(s.cols)] for _ in range(s.rows)]
    def scroll(s, n):
        fill = s.bg if s.flavour == "xterm" else DEFAULT
        for _ in range(min(abs(n), s.rows)):
            a, b = (s.top, s.bottom) if n > 0 else (s.bottom, s.top)
            del s.grid[a]; s.grid.insert(b, [s.blank(fill) for _ in range(s.cols)])

    def cut(s, row, c):
        """cell c is about to go: the other half of a wide character goes blank"""
        if 0 <= c < s.cols:
            if row[c][1] == 2 and c + 1 < s.cols: row[c + 1] = [" ", 1, row[c][2], row[c][3]]
            if row[c][1] == 0 and c > 0: row[c - 1] = [" ", 1, row[c - 1][2], row[c - 1][3]]

    def put(s, ch, width):
        if s.x + width > s.cols:
            assert not s.modes.get(7), "wrapped at the right edge"
            s.x = s.cols - width
        row = s.grid[s.y]
        for k in range(width): s.cut(row, s.x + k)
        row[s.x] = [ch, width, s.fg, s.bg]
        if width == 2: row[s.x + 1] = ["", 0, s.fg, s.bg]
        s.x += width; s.last = (ch, width)
        if s.flavour == "xterm": s.x = min(s.x, s.cols - 1)

    # ---- bytes
    def note(s, kind, n): s.stats[kind] = s.stats.get(kind, 0) + n
    def feed(s, data):
        s.bytes += len(data); s.buf += data; i = 0; b = s.buf
        while i < len(b):
            c = b[i]; start = i
            if c == 0x1B:
                if i + 1 >= len(b): break
                if b[i + 1] == 0x5B:
                    j = i + 2
                    while j < len(b) and 0x20 <= b[j] <= 0x3F: j += 1
                    if j >= len(b): break
                    s.csi(b[i + 2:j].decode(), chr(b[j])); i = j + 1; s.note("CSI " + chr(b[j]), i - start)
                elif b[i + 1] == 0x5D:
                    j = b.find(b"\x1b\\", i + 1)
                    if j < 0: break
                    s.osc(b[i + 2:j].decode()); i = j + 2; s.note("OSC", i - start)
                elif b[i + 1] == 0x5C: i += 2; s.note("ST", 2)                        # ends a sequence that a RESET has cut off; alone it means nothing
                else: raise ValueError(f"ESC {b[i + 1]:02x}")
            elif c == 8: s.x = max(0, min(s.x, s.cols if s.flavour == "kitty" else s.cols - 1) - 1); i += 1; s.note("BS", 1)
            elif c < 32 or c == 127: raise ValueError(f"control code {c:02x}")
            else:
                n = 1 if c < 0x80 else 2 if c < 0xE0 else 3
                if i + n > len(b): break
                ch = b[i:i + n].decode(); i += n; s.put(ch, 2 if 0x2E80 <= ord(ch) < 0xFFE8 else 1); s.note("text", n)
        s.buf = b[i:]

    def osc(s, t):
        p = t.split(";")
        if p[0] == "4":
            assert len(p) % 2 == 1 and len(p) > 1, "palette pairs"
            for k in range(1, len(p), 2):
                n = int(p[k]); assert 0 <= n < 256 and p[k + 1][0] == "#" and len(p[k + 1]) == 7, p[k + 1]
                s.palette[n] = tuple(int(p[k + 1][j:j + 2], 16) for j in (1, 3, 5))
        elif p[0] == "104": s.palette = {}
        elif p[0] == "2": s.title = p[1]
        else: raise ValueError("OSC " + t)

    def csi(s, p, f):
        if p[:1] == "?" and f in "hl":
            m = int(p[1:]); on = f == "h"
            if m == 2026: assert s.modes.get(2026, False) != on, "frame brackets do not match"; s.frames += on
            if m == 1049:
                s.grid = s.blank_screen() if on else s.main
                if not on: s.keyboard = 0
            s.modes[m] = on; return
        if p[:1] == "=" and f == "u": s.keyboard = int(p[1:].split(";")[0]); return
        if p == "?" and f == "u": s.asked.append("keyboard"); return
        assert not p or p[0].isdigit() or p[0] == ";", f"CSI {p} {f}"
        a = [int(v) if v else 0 for v in p.split(";")] if p else [0]
        n = max(1, a[0]); row = s.grid[s.y]
        if f == "H": s.y = min(n, s.rows) - 1; s.x = min(max(1, a[1] if len(a) > 1 else 1), s.cols) - 1
        elif f == "G": s.x = min(n, s.cols) - 1
        elif f == "C": s.x = min(min(s.x, s.cols - 1) + n, s.cols - 1)
        elif f == "B": s.x = min(s.x, s.cols - 1) if s.flavour == "kitty" else s.x; s.y = min(s.y + n, s.bottom if s.y <= s.bottom else s.rows - 1)
        elif f == "P":
            s.x = min(s.x, s.cols - 1); n = min(n, s.cols - s.x)
            if row[s.x][1] == 0: s.cut(row, s.x)
            if s.x + n < s.cols and row[s.x + n][1] == 0: row[s.x + n] = [" ", 1, DEFAULT, row[s.x + n][3]]
            del row[s.x:s.x + n]; row += [s.blank(s.bg) for _ in range(n)]
        elif f == "@":
            s.x = min(s.x, s.cols - 1); n = min(n, s.cols - s.x)
            if row[s.x][1] == 0: s.cut(row, s.x); row[s.x] = [" ", 1, DEFAULT, row[s.x][3]]
            row[s.x:s.x] = [s.blank(s.bg) for _ in range(n)]; del row[s.cols:]
            if row[-1][1] == 2: row[-1] = [" ", 1, DEFAULT, row[-1][3]]
        elif f == "S": s.scroll(n)
        elif f == "T": s.scroll(-n)
        elif f == "r":
            t = min(n, s.rows); b = min(a[1] if len(a) > 1 and a[1] else s.rows, s.rows)
            if b > t: s.top, s.bottom = t - 1, b - 1; s.x = s.y = 0
        elif f == "J": assert a == [2]; s.grid[:] = [[s.blank(s.bg) for _ in range(s.cols)] for _ in range(s.rows)]
        elif f == "b":
            assert s.last, "nothing to repeat"
            for _ in range(n): s.put(*s.last)
        elif f == "m":
            i = 0
            while i < len(a):
                v = a[i]
                if v == 0: s.fg = s.bg = DEFAULT
                elif v in (38, 48):
                    if a[i + 1] == 5: col = a[i + 2]; i += 2
                    else: assert a[i + 1] == 2; col = tuple(a[i + 2:i + 5]); assert len(col) == 3 and max(col) < 256; i += 4
                    if v == 38: s.fg = col
                    else: s.bg = col
                elif 30 <= v <= 37: s.fg = v - 30
                elif 90 <= v <= 97: s.fg = v - 82
                elif 40 <= v <= 47: s.bg = v - 40
                elif 100 <= v <= 107: s.bg = v - 92
                elif v == 49: s.bg = DEFAULT
                else: raise ValueError(f"SGR {p}")
                i += 1
        elif f == "t" and a == [18]: s.asked.append("size")
        elif f == "n" and a == [5]: s.asked.append("alive")
        else: raise ValueError(f"CSI {p} {f}")

    # ---- eyes
    def colour(s, v): return s.palette.get(v, ("unset", v)) if isinstance(v, int) else v
    def look(s, r, c):
        ch, w, fg, bg = s.grid[r][c]
        if w == 0: return ("half",)
        fg, bg = s.colour(fg), s.colour(bg)
        if ch == " ": return ("pixels", bg, bg)
        if ch == FULL: return ("pixels", fg, fg)
        if ch == UPPER: return ("pixels", fg, bg)
        if ch == LOWER: return ("pixels", bg, fg)
        return ("text", ch, fg, bg)
    def like_new(s): return s.modes.get(1049) is False and s.keyboard == 0 and not s.palette and s.fg == s.bg == DEFAULT and s.grid is s.main and all(on == SANE.get(m, False) for m, on in s.modes.items())


def picture(bb, windows, text, styles, points, last):
    """What the 50 x 160 cells should show, as look() would say it with palette indices for colours.
    bb[row][col] = (top, bottom); windows = [(x, y, w, h, base) or None] * 6; text = 2048 words; points = code points of codes 128..;
    last = last column on the terminal (a wide glyph must not hang over the edge)."""
    rows = []
    for r in range(50):
        raw = []
        for c in range(160):
            cell = ("pixels", *(bb[r][c] if r < 48 else (192, 192))); own = None
            for i in range(5, -1, -1):
                w = windows[i]
                if w and w[0] <= c < w[0] + w[2] and w[1] <= r < w[1] + w[3]:
                    v = text[(w[4] + (r - w[1]) * w[2] + c - w[0]) & 2047]; own = i
                    if v & 0xFFF: cell = ("half" if v & 0xFFF == 0xFFF else "text", v & 0xFFF, v >> 12)
                    break
            raw.append((cell, own))
        line = []
        for c, (cell, own) in enumerate(raw):
            if cell[0] == "pixels": line.append(cell); continue
            kind, code, style = cell; bg, fg = styles[style] >> 8, styles[style] & 255
            wide = lambda q: q[0][0] == "text" and q[0][1] >= 256 and q[1] == own
            if kind == "half" and c > 0 and c <= last and wide(raw[c - 1]): line.append(("half",)); continue
            if kind == "half" or (code >= 256 and not (c < last and raw[c + 1][0][0] == "half" and raw[c + 1][1] == own)): code = 32
            line.append(("pixels", bg, bg) if code == 32 else ("text", chr(code if code < 128 else points[code - 128]), fg, bg))
        rows.append(line)
    return rows
