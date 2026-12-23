#!/usr/bin/env python3
"""Instruction-set simulator of claw_core, exact to the clock slot.

One call of `round()` is one turn of the barrel (32 clocks). Reads and writes happen in
slot order, and SPAWN / KILL requests are applied in the same slot as in the RTL, so
programs that share memory between threads behave the same (RND excepted).

    m = Machine(code, data, spare); m.run_until_idle(); m.tick(); print(m.dbg)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import isa
from isa import M16, s16

NAME = {v[0]: k for k, v in isa.ALU.items()}
HALTED, RUNNING, SLEEPING = range(3)
S = s16

BINARY = dict(
    ADD=lambda a, b: a + b, SUB=lambda a, b: a - b, AND=lambda a, b: a & b, OR=lambda a, b: a | b, XOR=lambda a, b: a ^ b,
    SHL=lambda a, b: a << (b & 15), SHR=lambda a, b: a >> (b & 15), SAR=lambda a, b: S(a) >> (b & 15), MUL=lambda a, b: a * b,
    MULQ8=lambda a, b: (S(a) * S(b)) >> 8, MULH=lambda a, b: (S(a) * S(b)) >> 16, DIVU=lambda a, b: a // b if b else M16,
    MODU=lambda a, b: a % b if b else a, EQ=lambda a, b: int(a == b), NE=lambda a, b: int(a != b), LTS=lambda a, b: int(S(a) < S(b)),
    LES=lambda a, b: int(S(a) <= S(b)), GTS=lambda a, b: int(S(a) > S(b)), GES=lambda a, b: int(S(a) >= S(b)), LTU=lambda a, b: int(a < b),
    GEU=lambda a, b: int(a >= b), MINS=lambda a, b: min(S(a), S(b)), MAXS=lambda a, b: max(S(a), S(b)), HASH=isa.hash16, NOISE=isa.noise8)
UNARY = dict(
    NEG=lambda a, x: -a, INV=lambda a, x: ~a, LNOT=lambda a, x: int(a == 0), ABS=lambda a, x: abs(S(a)), SGN=lambda a, x: (S(a) > 0) - (S(a) < 0),
    SXT8=lambda a, x: (a & 255) - (256 if a & 128 else 0), SWAPB=lambda a, x: (a << 8) | (a >> 8), SHLI=lambda a, x: a << (x & 15),
    SHRI=lambda a, x: a >> (x & 15), SARI=lambda a, x: S(a) >> (x & 15), MULI=lambda a, x: a * x, SIN8=lambda a, x: isa.SIN_TABLE[a & 255])


class Fault(Exception):
    pass


class Thread:
    def __init__(self, tid):
        self.tid, self.st, self.pc, self.ds, self.rs, self.tls, self.wake = tid, HALTED, 0, [], [], [0] * isa.TLS_WORDS, 0
        self.max_ds = self.max_rs = self.count = 0


class Machine:
    def __init__(self, code, data=(), spare=()):
        self.code = list(code) + [0] * (32768 - len(code))
        self.spare = list(spare) + [0] * (4096 - len(spare))
        self.mem = [v & M16 for v in data] + [0] * (65536 - len(data))
        self.th = [Thread(i) for i in range(32)]
        self.th[0].st = RUNNING
        self.now, self.clock, self.dbg = 0, 0, []
        self.requests, self.lock, self.owner, self.div_free = [], 0, 0, 0
        self.seed = 1

    # bus hooks for games: override to model registers
    def read(self, a):
        return self.mem[a & M16]

    def write(self, a, v):
        self.mem[a & M16] = v & M16

    def random16(self):
        x = self.seed
        x ^= (x << 13) & 0xFFFFFFFF
        x ^= x >> 17
        x ^= (x << 5) & 0xFFFFFFFF
        self.seed = x
        return x >> 8 & M16

    def round(self):
        base = self.clock
        for t in self.th:
            c = base + t.tid
            if self.requests and self.requests[0][0] == c:
                _, _, kill, pc, arg = self.requests.pop(0)
                t.ds, t.rs, t.pc, t.st = [arg], [], pc, HALTED if kill else RUNNING
                if self.owner == t.tid:
                    self.lock = 0
                continue
            if t.st == RUNNING or (t.st == SLEEPING and not (self.now - t.wake) & 0x8000):
                t.st = RUNNING
                self.execute(t, c)
        self.clock = base + 32

    def post(self, c, tid, kill, pc, arg):
        """SPAWN or KILL issued in clock c: takes effect in the target's next slot."""
        p = c + 7
        self.requests.append((p + (tid - p) % 32, tid, kill, pc, arg))

    def execute(self, t, c):
        pc, w, d = t.pc, self.code[t.pc], t.ds
        t.count += 1
        t.pc = (pc + 1) & 0x7FFF
        cls = w >> 16

        def pop():
            if not d:
                raise Fault(f"stack underflow, thread {t.tid} pc {pc:04X} {isa.disasm(w)}")
            return d.pop()

        def push(v):
            d.append(v & M16)

        if cls == 0:
            push(w)
        elif cls == 1:
            mop, imm = (w >> 13) & 7, w & 0x1FFF
            if mop == 0:
                push(self.read(imm))
            elif mop == 1:
                self.write(imm, pop())
            elif mop == 2:
                push(self.read(pop() + imm))
            elif mop == 3:
                i = pop()
                self.write(i + imm, pop())
            elif mop == 4:
                sub, n = (w >> 10) & 7, w & 63
                s4 = (w >> 6 & 15) - (16 if w & 0x200 else 0)
                if sub == 0:
                    push(t.tls[n])
                elif sub == 1:
                    t.tls[n] = pop()
                elif sub == 2:
                    t.tls[n] = pop()
                    push(t.tls[n])
                elif sub == 3:
                    t.tls[n] = (t.tls[n] + s4) & M16
                elif sub == 4:
                    t.tls[n] = s4 & M16
                else:
                    self.write(w & 1023, sub - 5)
            elif mop == 5:
                push(pop() + imm - (0x2000 if imm & 0x1000 else 0))
            elif mop == 6:
                push(pop() & imm)
            else:
                v, a = (imm & 0xFFF) - (0x1000 if imm & 0x800 else 0), S(pop())
                push(int(a < v if imm & 0x1000 else a == v))
        elif cls == 2:
            if not w & 0x8000:
                t.pc = w & 0x7FFF
            elif (pop() == 0) != bool(w & 0x4000):
                t.pc = pc & 0x4000 | w & 0x3FFF
        elif not w & 0x8000:
            t.rs.append(t.pc)
            t.pc = w & 0x7FFF
        else:
            op, aux, ret = NAME.get((w >> 8) & 63), w & 255, bool(w & 0x4000)
            if op in ("SPAWN", "KILL") and any(r[0] >= c + 6 for r in self.requests):
                t.pc = pc           # port busy, run again
                return
            if op in ("DIVU", "MODU"):
                if c < self.div_free:
                    t.pc = pc
                    return
                self.div_free = c + 17
            if op == "LOCK" and self.lock and self.owner != t.tid:
                t.pc = pc
                return
            if op == "NOP":
                pass
            elif op in BINARY:
                b, a = pop(), pop()
                push(int(BINARY[op](a, b)))
            elif op in UNARY:
                push(int(UNARY[op](pop(), aux)))
            elif op == "DUP":
                a = pop()
                push(a)
                push(a)
            elif op == "DROP":
                pop()
            elif op == "SWAP":
                b, a = pop(), pop()
                push(b)
                push(a)
            elif op == "OVER":
                b, a = pop(), pop()
                push(a)
                push(b)
                push(a)
            elif op == "NIP":
                b = pop()
                pop()
                push(b)
            elif op == "CALLI":
                a = pop() & 0x7FFF
                if not ret:
                    t.rs.append(t.pc)
                t.pc, ret = a, False
            elif op == "LDC":
                a = pop() & 0x7FFF
                push(self.read(a - isa.LDC_DATA) if a >= isa.LDC_DATA else self.spare[a - isa.LDC_SPARE] if a >= isa.LDC_SPARE else self.code[a])
            elif op == "LDE":
                push(self.read(0x1000 + (pop() & 63) * 16 + (aux & 15)))
            elif op == "STE":
                e = pop()
                self.write(0x1000 + (e & 63) * 16 + (aux & 15), pop())
            elif op == "RND":
                push(self.random16())
            elif op == "RNDN":
                push((self.random16() * pop()) >> 16)
            elif op == "WAIT":
                t.wake, t.st = (self.now + max(S(pop()), 1)) & M16, SLEEPING
            elif op == "HALT":
                t.st = HALTED
            elif op == "SPAWN":
                x, f = pop(), pop()
                self.post(c, x & 31, False, f & 0x7FFF, x >> 5)
            elif op == "KILL":
                self.post(c, pop() & 31, True, 0, 0)
            elif op == "TID":
                push(t.tid)
            elif op == "TLIVE":
                x = pop() & 31
                alive = self.th[x].st != HALTED
                for r in self.requests:
                    if r[1] == x and r[0] <= c + 6:
                        alive = not r[2]
                push(int(alive))
            elif op == "DBG":
                self.dbg.append((t.tid, pop()))
            elif op == "NOW":
                push(self.now)
            elif op == "LOCK":
                self.lock, self.owner = self.lock + 1, t.tid
                if self.lock > 7:
                    raise Fault("lock nested too deeply")
            elif op == "UNLK":
                if not self.lock or self.owner != t.tid:
                    raise Fault(f"thread {t.tid} gives back a lock it does not hold")
                self.lock -= 1
            else:
                raise Fault(f"bad instruction {w:05X} at {pc:04X}")
            if ret:
                if t.rs:
                    t.pc = t.rs.pop()
                else:
                    t.st = HALTED
            if t.st == HALTED and self.owner == t.tid:
                self.lock = 0
        t.max_ds, t.max_rs = max(t.max_ds, len(d)), max(t.max_rs, len(t.rs))
        if len(d) > isa.STACK_DEPTH or len(t.rs) > isa.RSTACK_DEPTH:
            raise Fault(f"stack overflow, thread {t.tid} pc {pc:04X}")

    def idle(self):
        return not self.requests and all(t.st != RUNNING for t in self.th)

    def run_until_idle(self, limit=2000000):
        n = 0
        while True:
            self.round()
            n += 1
            if self.idle():
                return n
            if n > limit:
                raise Fault("runs without end")

    def tick(self):
        self.now = (self.now + 1) & M16
        return self.run_until_idle()
