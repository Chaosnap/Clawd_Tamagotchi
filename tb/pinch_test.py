#!/usr/bin/env python3
"""Pinch compiler: runs tb/pinch/lang.pin on the instruction-set simulator and checks the error messages."""
import os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import isa
from iss import Machine
from pinch import Compiler, PinchError


def program(path, lang=1, compact=True):
    c = Compiler(os.path.dirname(path), lang, compact=compact)
    c.compile(os.path.basename(path))
    return c


def run(c, ticks=60, fill=0):
    m = Machine(c.code, [fill] * c.data_words + c.data[c.data_words:], c.spare)      # constants lie behind the variables
    m.run_until_idle()
    for _ in range(ticks):
        m.tick()
    return m


ERRORS = [  # source, part of the message
    ("func main() { f(); } func f() { g(); } func g() { f(); }", "recursion is not possible: f -> g -> f"),
    ("func main() { x = 1; }", "'x' is not defined"),
    ("func main() { var x; x = y; }", "'y' is not defined"),
    ("func main() { while (1) { dbg(1); } }", "needs a wait"),
    ("func main() { lock { wait(1); } }", "may sleep"),
    ("func z() { wait(3); } func main() { lock { z(); } }", "may sleep"),
    ("var a[4]; func main() { a[4] = 1; }", "outside"),
    ("var a[4]; func main() { a = 1; }", "cannot be assigned"),
    ("func f(a) { } func main() { f(); }", "needs 1 argument"),
    ("func f() { } func main() { dbg(f()); }", "does not give a value"),
    ("record r[3] { a, b } func main() { r[1].c = 2; }", "no field 'c'"),
    ("func main() { switch (1) { case 1: dbg(1); case 1: dbg(2); } }", "occurs twice"),
    ("func main() { break; }", "break outside"),
    ("func main() { 3; }", "does nothing"),
    ("func main() { dbg(1) }", "expected ';'"),
    ("func main() { dbg(70000); }", "16 bits"),
    ("func main() { var a, a; }", "already declared"),
    ("var a; var a; func main() { }", "already defined"),
    ("var wait; func main() { }", "built-in"),
    ("persist var a[600]; func main() { }", "save image"),
    ("var a[4000]; persist var b; func main() { a[1] = b; }", "data memory has"),
    ("func f(a, b) { } func main() { spawn(1, f, 2); }", "at most one parameter"),
    ("table T1 = { f, g }; func f(a) { } func g() { } func main() { call(T1[now()], 1); }", "needs 0 arguments"),
    ("func main() { dbg(\"a); }", "unexpected character"),
    ("const A = B; const B = A; func main() { dbg(A); }", "defined by itself"),
    ("table P { a, b } = { 1, 2, 3 }; func main() { dbg(P[now()].a); }", "do not fill rows"),
    ("func main() { var " + ", ".join(f"v{i}" for i in range(70)) + "; }", "local words"),
    ("func main() { dbg(" + "+(".join(f"now()*{i}" for i in range(3, 25)) + ")" * 22 + "; }", "stack elements"),
    ("func main() { f0(); } " + " ".join(f"func f{i}() {{ f{i+1}(); dbg({i}); }}" for i in range(17)) + " func f17() { dbg(1); }", "nests"),
    ("include \"nowhere.pin\"; func main() { }", "no such file"),
]


PACKED = """
table S = { "the cat and the hat and the bat and the rat", "then @ the @ the @ other\\n", T("the thin thing", "你好你好你好吗你好好好你"), "\\s4the · the · the · thud…", "", "the" };
func sbyte(p) { var w = ldc(p >>> 1); return p & 1 ? hi(w) : lo(w); }
func show(s) {
  var p = s << 1, q = 0, b;
  while (1) {
    if (q) { b = q; q = 0; } else { b = sbyte(p); p++; }
    if (b >= PAIR0) { q = ldc(pairs() + b); b = lo(q); q = hi(q); }
    if (!b) { dbg(0); return; }
    if (b < 8) { if (!q) { q = sbyte(p); p++; } b = b << 8 | q; q = 0; }
    dbg(b);
  }
}
func main() { var i; for (i = 0; i < len(S); i++) { show(S[i]); wait(1); } }
"""


def main():
    bad = 0
    c = program(os.path.join(HERE, "pinch", "lang.pin"))
    m = run(c)
    if m.dbg[-1:] != [(0, 0xD0E)] or m.dbg[-2] != (0, 0) or any(v == 0xBAD0 for _, v in m.dbg):
        bad += 1
        print("FAIL lang.pin", m.dbg[:12], m.dbg[-3:])
    checks = m.dbg[-3][1] if len(m.dbg) > 2 else 0
    depth, calls = max(t.max_ds for t in m.th), max(t.max_rs for t in m.th)
    if depth > c.max_ds or calls > c.max_rs:
        bad += 1
        print(f"FAIL stack estimate {c.max_ds}/{c.max_rs}, really {depth}/{calls}")
    # variables start with their initial values whatever the RAM held before
    m2 = run(c, fill=0xDEAD)
    if m2.dbg != m.dbg:
        bad += 1
        print("FAIL start-up code does not clear the variables")
    # looking for repeated code must not change what the program does
    c3 = program(os.path.join(HERE, "pinch", "lang.pin"), compact=False)
    m3 = run(c3)
    if m3.dbg != m.dbg or not c.shared or c3.shared or len(c.code) >= len(c3.code):
        bad += 1
        print("FAIL shared pieces change the program", len(c.shared), len(c.code), len(c3.code))
    with tempfile.TemporaryDirectory() as d:
        for src, want in ERRORS:
            p = os.path.join(d, "e.pin")
            open(p, "w").write(src)
            try:
                program(p)
                got = "no error"
            except PinchError as e:
                got = str(e)
            if want not in got:
                bad += 1
                print(f"FAIL expected '{want}' for: {src[:70]}\n     got: {got}")
        # text: styles, line breaks, wide characters, both languages
        open(p, "w").write('table S = { "A\\s3b\\n", T("é", "你好你") }; func main() { dbg(S[0]); dbg(S[1]); }')
        for lang in (0, 1):
            c2 = program(p, lang)
            a = [v for _, v in run(c2, 0).dbg]
            t = [((c2.data[x - isa.LDC_DATA:] if x >= isa.LDC_DATA else c2.code[x:]) + [0] * 8)[:4] for x in a]
            by = [[w >> s & 255 for w in ws for s in (0, 8)] for ws in t]
            want = [[0x41, 0x13, 0x62, 10, 0], [[0x80, 0], [1, 0, 1, 1, 1, 0, 0]][lang]]
            if any(x[:len(y)] != y for x, y in zip(by, want)):
                bad += 1
                print("FAIL text", lang, by, want)
        # packed text comes back as it was
        open(p, "w").write(PACKED.replace("\\\\", "\\"))
        for lang in (0, 1):
            c2 = program(p, lang)
            got = [v for _, v in run(c2, 40).dbg]
            want = []
            for s in ("the cat and the hat and the bat and the rat", "then @ the @ the @ other\n", ("the thin thing", "你好你好你好吗你好好好你")[lang], "\x14the · the · the · thud…", "", "the"):
                want += [c2.glyphs.get(ch, ord(ch)) for ch in s] + [0]
            if got != want or len(c2.pairs) < 3:
                bad += 1
                print("FAIL packed text", lang, len(c2.pairs), got, want)
        # text that does not fit into the data memory lies in the spare bits of the picture memory, the rest in the code memory
        lines = [f"line number {i:03d} of many" for i in range(420)]
        extra = "".join(f'dbg(crc("{x}")); ' for x in lines)
        crc = "func crc(s) { var v = 0, w; do { w = ldc(s); s++; v = v * 3 + w; } while (lo(w) && hi(w)); return v; } "
        src = PACKED.replace("\\\\", "\\").replace("func main() {", crc + "var big[3990]; func main() { big[now()] = 1; " + extra)
        open(p, "w").write(src)
        c2 = program(p, 0)
        got = [v for _, v in run(c2, 40).dbg]
        home = [sum(lo <= a < lo + 0x1000 for a in c2.str_pc.values()) for lo in (isa.LDC_DATA, isa.LDC_SPARE)] + [sum(a < isa.LDC_SPARE for a in c2.str_pc.values())]
        want = []
        for x in lines:
            v = 0
            for w in c2.strings[x]:
                v = v * 3 + w & 0xFFFF
            want.append(v)
        for s in ("the cat and the hat and the bat and the rat", "then @ the @ the @ other\n", "the thin thing", "\x14the · the · the · thud…", "", "the"):
            want += [c2.glyphs.get(ch, ord(ch)) for ch in s] + [0]
        c2.write(os.path.join(d, "mem"), d)
        nib = [[int(x, 16) for x in open(os.path.join(d, "mem", f"gfx_b{b}.mem")).read().split()] for b in range(4)]
        if [sum((nib[b][i] >> 32) << 4 * b for b in range(4)) for i in range(isa.SPARE_WORDS)] != c2.spare:
            bad += 1
            print("FAIL spare bits in the picture files")
        if got != want or min(home) < 3 or len(set(want[:420])) < 350:
            bad += 1
            print("FAIL text in three memories", home, got[:12], len(got), len(want))
    if not bad:
        print(f"PASS {checks} language checks, {len(ERRORS)} error messages, stack {depth} of {c.max_ds}, calls {calls} of {c.max_rs}, {c.report()}")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
