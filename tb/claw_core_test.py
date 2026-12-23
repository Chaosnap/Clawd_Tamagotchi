#!/usr/bin/env python3
"""Random and directed programs for claw_core, compared with tools/iss.py word by word."""
import os, random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import isa
from iss import Machine
from pinch import Compiler
A, L, E, T = isa.enc_alu, isa.enc_lit, isa.enc_mem, isa.enc_tls
EXE = os.path.abspath(sys.argv[1]); BASE = os.path.join(os.path.dirname(EXE), "runs")


class Asm:
    def __init__(self): self.c, self.lab, self.fix = [], {}, []
    def at(self, n): self.lab[n] = len(self.c); return self
    def put(self, *ws):
        for w in ws:
            if isinstance(w, tuple): self.fix.append((len(self.c), w)); self.c.append(0)
            else: self.c.append(w)
        return self
    def done(self, base=0):
        for i, (k, n) in self.fix: self.c[i] = {"lit": L, "jmp": isa.enc_jmp, "jz": isa.enc_jz, "jnz": isa.enc_jnz, "call": isa.enc_call}[k](self.lab[n] + base)
        return [isa.enc_jmp(base)] + [0] * (base - 1) + self.c if base else self.c


TWO = [k for k, v in isa.ALU.items() if v[1] == 2 and v[2] == 1]
ONE = [k for k, v in isa.ALU.items() if v[1] == 1 and v[2] == 1 and k not in ("RNDN", "LDE", "TLIVE", "LDC")]
def value(R): return R.choice([0, 1, 2, 0x7FFF, 0x8000, 0xFFFF, R.randrange(65536), R.randrange(65536), R.randrange(256), R.randrange(-16, 16) & 0xFFFF])


def straight(R, n, a, shared=0x40, base=0x10):
    """n random instructions without jumps; leaves the stack as it was. Shared data words base.., bus words."""
    d = 0
    def glob(): return R.choice([base + R.randrange(shared), 0x1000 + R.randrange(64), 0x1540 + R.randrange(32)])
    for _ in range(n):
        k = R.random()
        if d < 2 or (k < .2 and d < 11): a.put(L(value(R))); d += 1
        elif k < .5: a.put(A(R.choice(TWO))); d -= 1
        elif k < .6: a.put(A(R.choice(ONE), R.randrange(256)))
        elif k < .63 and d < 11: a.put(A("DUP")); d += 1
        elif k < .66 and d < 11: a.put(A("OVER")); d += 1
        elif k < .69: a.put(A("SWAP"))
        elif k < .71: a.put(E("ADDI", R.randrange(8192)))
        elif k < .73: a.put(E("ANDI", R.randrange(8192)))
        elif k < .75: a.put(R.choice([isa.enc_eqi, isa.enc_lti])(R.randrange(-2048, 2048)))
        elif k < .78: a.put(T("STL", R.randrange(8))); d -= 1
        elif k < .81 and d < 11: a.put(T("LDL", R.randrange(8))); d += 1
        elif k < .82: a.put(T("TEE", R.randrange(8)))
        elif k < .825: a.put(T("INCL", R.randrange(8), R.randrange(-8, 8)))
        elif k < .83: a.put(R.choice([T("SETL", R.randrange(8), R.randrange(-8, 8)), isa.enc_global(R.choice(["CLRG", "ONEG"]), base + R.randrange(shared))]))
        elif k < .86: a.put(E("STG", glob())); d -= 1
        elif k < .89 and d < 11: a.put(E("LDG", glob())); d += 1
        elif k < .91 and d < 10: a.put(L(R.choice([0x4000, base, 0x1000]) + R.randrange(32)), E("LDX", R.randrange(16))); d += 1
        elif k < .93 and d < 11: a.put(L(R.choice([0x4000, base, 0x1000]) + R.randrange(32)), E("STX", R.randrange(16))); d -= 1
        elif k < .94: a.put(A("LDE", R.randrange(16)))
        elif k < .95: a.put(A("STE", R.randrange(16))); d -= 2
        elif k < .9525: a.put(E("ANDI", 1023), L(R.choice([0, 0x4000, 0x4400, 0x6000, 0x6C00])), A("OR"), A("LDC"))      # 0x6...: spare bits of the picture memory
        elif k < .955: a.put(E("ANDI", 1023), E("ADDI", R.choice([-4096, -3072])), A("LDC"))      # reads the data RAM: 0x7000 is the same as 0xF000
        elif k < .96 and d < 11: a.put(A(R.choice(["TID", "NOW"]))); d += 1
        elif k < .97: a.put(A("LOCK"), A("NOP"), A("UNLK"))
        elif k < .975 and d < 11: a.put(A("RND"), A("DUP"), A("SUB")); d += 1
        else: a.put(A("DBG")); d -= 1
    while d: a.put(A("DBG")); d -= 1


def single(seed):
    R = random.Random(seed); a = Asm(); straight(R, 9000, a); a.put(A("HALT"))
    return a.done(), 0


def threads(seed, base=0):
    """12 threads with calls, loops, waits, a locked counter and unlocked shared words; base 0x4000: in the upper 16K words."""
    R = random.Random(seed); a = Asm(); ids = R.sample(range(1, 32), 12)
    for i, t in enumerate(ids): a.put(("lit", f"w{i}"), L(R.randrange(2048) << 5 | t), A("SPAWN"))
    a.put(A("HALT"))
    for i, t in enumerate(ids):
        a.at(f"w{i}").put(A("DBG"), L(R.randrange(2, 5)), T("STL", 60)).at(f"l{i}"); straight(R, 120, a)
        a.put(("call", f"f{R.randrange(4)}"), A("LOCK"), E("LDG", 8), E("ADDI", 1), E("STG", 8), A("UNLK"))
        a.put(L(R.choice([0, 1, 1, 2, 5, 0xFFFF])), A("WAIT"), T("INCL", 60, -1), T("LDL", 60), *([("jz", f"e{i}"), ("jmp", f"l{i}")] if i & 1 else [("jnz", f"l{i}")]))
        a.at(f"e{i}").put(*([A("HALT")] if R.random() < .5 else [A("NOP", ret=True)]))
    for f in range(4):
        a.at(f"f{f}"); straight(R, 30, a)
        if f: a.put(("lit", f"f{f-1}"), A("CALLI"))
        straight(R, 10, a); a.put(L(f), A("DROP", ret=True))
    return a.done(base), 40


def spawning(seed):
    """Threads that restart and kill each other, with TLIVE right behind."""
    R = random.Random(seed); a = Asm()
    a.put(("lit", "b"), L(7), A("SPAWN"))
    for r in range(60):
        t = R.randrange(8, 32); a.put(("lit", "w"), L(R.randrange(2048) << 5 | t), A("SPAWN"))
        if R.random() < .4: a.put(L(t), A("KILL"))
        if R.random() < .3: a.put(L(R.randrange(3)), A("WAIT"))
    a.put(L(200), A("WAIT"), ("lit", "s"), L(77 << 5), A("SPAWN"), A("HALT"))
    a.at("s").put(A("DBG"), L(0), A("KILL"), L(1), A("HALT"))
    a.at("b").put(A("DBG"))
    for r in range(40):
        t = R.randrange(8, 32); a.put(("lit", "x"), L(R.randrange(2048) << 5 | t), A("SPAWN"), L(t), A("KILL"))
        if R.random() < .5: a.put(L(1), A("WAIT"))
    a.put(A("HALT"))
    a.at("w").put(T("STL", 0)); a.at("w2").put(T("LDL", 0), A("DBG"), A("TID"), A("DBG"), L(1), A("WAIT"), T("INCL", 1, 1), T("LDL", 1), E("ANDI", 7), ("jz", "we"), ("jmp", "w2")); a.at("we").put(A("NOP", ret=True))
    a.at("x").put(A("DBG"), L(3), A("WAIT"), A("HALT"))
    return a.done(), 260


def alive(me):
    """SPAWN, KILL then TLIVE at once, for every distance between the two slots."""
    a = Asm()
    if me: a.put(("lit", "m"), L(me), A("SPAWN"), A("HALT")); a.at("m").put(A("DROP"))
    else: a.put(("jmp", "m")); a.at("m")
    for t in range(32):
        if t != me: a.put(L(t), ("lit", "w"), L(t), A("SPAWN"), A("TLIVE"), A("DBG"), L(t), L(t), A("KILL"), A("TLIVE"), A("DBG"))
    a.put(A("HALT")); a.at("w").put(A("NOP"), ("jmp", "w"))
    return a.done(), 0


def counters(lock):
    """32 threads count together: every step must arrive when the lock is used."""
    a = Asm()
    for t in range(31, 0, -1): a.put(("lit", "w"), L(t), A("SPAWN"))
    a.put(L(0), ("call", "w"), L(20), A("WAIT"), E("LDG", 5), A("DBG"), A("HALT"))
    a.at("w").put(A("DROP"), L(100), T("STL", 0)).at("l")
    a.put(*([A("LOCK")] if lock else []), E("LDG", 5), E("ADDI", 1), E("STG", 5), *([A("UNLK")] if lock else []), T("INCL", 0, -1), T("LDL", 0), ("jz", "e"), ("jmp", "l"))
    a.at("e").put(A("NOP", ret=True))
    return a.done(), 25


def maths(seed):
    """Two-operand instructions with corner values, one after the other."""
    R = random.Random(seed); a = Asm()
    for k in range(3800):
        op = ["DIVU", "MODU", "HASH", "NOISE", "MULQ8", "MULH", "MINS", "SAR"][k % 8]
        a.put(L(value(R)), L(value(R)), A(op), A("DBG"))
    a.put(A("HALT"))
    return a.done(), 0


def language():
    """tb/pinch/lang.pin as compiled by tools/pinch.py"""
    c = Compiler(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pinch"), 1); c.compile("lang.pin")
    return c.code, 60, c.data, c.spare


def run(job):
    name, (code, ticks, *own) = job
    assert len(code) <= 20480, name
    d = os.path.join(BASE, name); os.makedirs(os.path.join(d, "mem"), exist_ok=True)
    code = code + [0] * (16384 - len(code)); code += [i * 40503 & 0xFFFF for i in range(20480 - len(code))]; data = [(i * 40503) & 0xFFFF for i in range(4096)]; data[5] = data[8] = 0
    spare = [(i * 27717 + 99) & (0xFFFF if i < 2048 else 0xFFF) for i in range(4096)]
    if own: data, spare = own[0], own[1] + [0] * (4096 - len(own[1]))
    for b in range(5): open(f"{d}/mem/code_b{b}.mem", "w").write("\n".join("%05x" % w for w in code[b * 4096:b * 4096 + 4096]) + "\n")
    open(f"{d}/mem/data.mem", "w").write("\n".join("%04x" % w for w in data) + "\n")
    open(f"{d}/mem/spare.mem", "w").write("\n".join("%04x" % w for w in spare) + "\n")
    out = subprocess.run([EXE, f"+ticks={ticks}"], cwd=d, capture_output=True, text=True, timeout=300).stdout
    got = [(int(x), int(y)) for x, y in re.findall(r"^DBG (\d+) (\d+)$", out, re.M)]
    m = Machine(code, data, spare); m.run_until_idle()
    for _ in range(ticks): m.tick()
    if "FAIL" in out or "CLAW" in out or "END" not in out: return name, 0, out[-400:]
    if got != m.dbg:
        k = next((i for i, (x, y) in enumerate(zip(got, m.dbg)) if x != y), min(len(got), len(m.dbg)))
        return name, 0, f"differs at {k}: rtl {got[k:k+4]} iss {m.dbg[k:k+4]} ({len(got)}, {len(m.dbg)} values)"
    live = sum((t.st != 0) << i for i, t in enumerate(m.th))
    if f"LIVE {live:08x}" not in out: return name, 0, "live threads differ: " + re.search("LIVE.*", out).group(0) + f" iss {live:08x}"
    if name == "count_locked" and got[-1][1] != 3200: return name, 0, f"counted {got[-1][1]}"
    if name == "count_free" and got[-1][1] == 3200: return name, 0, "expected lost updates without the lock"
    return name, len(got), None


jobs = [(f"single{s}", single(s)) for s in range(10)] + [(f"threads{s}", threads(s, 0x4000 * (s > 11))) for s in range(16)] + [(f"spawn{s}", spawning(s)) for s in range(8)]
jobs += [(f"alive{s}", alive(s)) for s in (0, 13, 31)] + [("count_locked", counters(True)), ("count_free", counters(False))] + [(f"maths{s}", maths(s)) for s in range(4)] + [("language", language())]
total = bad = 0
with ThreadPoolExecutor(6) as ex:
    for name, n, err in ex.map(run, jobs):
        total += n
        if err: bad += 1; print("FAIL", name, err)
if not bad: print(f"PASS {len(jobs)} programs, {total} values equal to the instruction-set simulator")
