#!/usr/bin/env python3
"""Pinch compiler: game scripts -> CLAW-18 machine code. The language is described in docs/spec/PINCH.md.

    python3 tools/pinch.py game/main.pin --lang zh

Passes: lexer and parser -> declarations -> reachability and thread analysis -> code generation
per function -> peephole -> overlay of thread-local words and stack check -> link.
"""
import argparse
import json
import os
import re
import shutil
import sys
import unicodedata
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import isa

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
M16 = 0xFFFF
DATA_WORDS, SAVE_WORDS, CP_CODES = 4096, 512, 1024


class PinchError(Exception):
    pass


def fail(pos, msg):
    raise PinchError(f"{pos[0]}:{pos[1]}: {msg}" if pos else msg)


def s16(v):
    v &= M16
    return v - 0x10000 if v & 0x8000 else v


# ------------------------------------------------------------------------- lexer
TOKEN = re.compile(r"""
    (?P<ws>\s+|//[^\n]*|/\*.*?\*/)
  | (?P<num>0x[0-9A-Fa-f_]+|0b[01_]+|\d[\d_]*)
  | (?P<name>[A-Za-z_]\w*)
  | (?P<str>"(?:\\.|[^"\\\n])*")
  | (?P<chr>'(?:\\.|[^'\\\n])')
  | (?P<op>>>>=|>>>|<<=|>>=|\+\+|--|&&|\|\||[-+*/%&|^=!<>]=|<<|>>|[-+*/%&|^~!<>=?:;,.(){}\[\]@])
""", re.X | re.S)


def lex(text, fname):
    out, i, line = [], 0, 1
    while i < len(text):
        m = TOKEN.match(text, i)
        if not m:
            fail((fname, line), f"unexpected character {text[i]!r}")
        kind, s = m.lastgroup, m.group()
        if kind != "ws":
            out.append((kind, s, (fname, line)))
        line += s.count("\n")
        i = m.end()
    out.append(("end", "", (fname, line)))
    return out


class Node:
    __slots__ = ("k", "pos", "a", "b", "c", "d")

    def __init__(self, k, pos, a=None, b=None, c=None, d=None):
        self.k, self.pos, self.a, self.b, self.c, self.d = k, pos, a, b, c, d


# ------------------------------------------------------------------------ parser
PREC = [["||"], ["&&"], ["|"], ["^"], ["&"], ["==", "!="], ["<", "<=", ">", ">="], ["<<", ">>", ">>>"], ["+", "-"], ["*", "/", "%"]]
ASSIGN = {"=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>="}
ESC = {"n": "\n", "\\": "\\", '"': '"', "'": "'"}


class Parser:
    def __init__(self, comp, fname):
        self.comp = comp
        path = os.path.join(comp.root, fname)
        if not os.path.exists(path):
            fail(None, f"no such file: {fname}")
        with open(path, encoding="utf-8") as f:
            self.t = lex(f.read(), fname)
        self.i = 0

    # token helpers
    @property
    def tok(self):
        return self.t[self.i]

    def peek(self, s, off=0):
        k = self.t[min(self.i + off, len(self.t) - 1)]
        return k[0] in ("op", "name") and k[1] == s

    def take(self, s):
        if self.peek(s):
            self.i += 1
            return True
        return False

    def need(self, s):
        if not self.take(s):
            fail(self.tok[2], f"expected '{s}' before '{self.tok[1]}'")

    def name(self):
        k, s, pos = self.tok
        if k != "name":
            fail(pos, f"expected a name before '{s}'")
        self.i += 1
        return s

    # declarations
    def file(self):
        while self.tok[0] != "end":
            self.decl()

    def decl(self):
        c, pos = self.comp, self.tok[2]
        if self.take("include"):
            k, s, p = self.tok
            if k != "str":
                fail(p, "expected a file name")
            self.i += 1
            self.need(";")
            c.include(s[1:-1])
            return
        if self.take("const"):
            while True:
                n = self.name()
                self.need("=")
                c.define(n, pos, kind="const", expr=self.expr())
                if not self.take(","):
                    break
            self.need(";")
            return
        if self.take("enum"):
            self.need("{")
            prev, off = None, 0
            while not self.peek("}"):
                p, n = self.tok[2], self.name()
                if self.take("="):
                    prev, off = self.expr(), 0
                e = Node("num", p, off) if prev is None else Node("bin", p, "+", prev, Node("num", p, off))
                c.define(n, p, kind="const", expr=e)
                off += 1
                if not self.take(","):
                    break
            self.need("}")
            self.need(";")
            return
        if self.take("inline"):
            n = self.name()
            self.need("(")
            ps = []
            while not self.take(")"):
                ps.append(self.name())
                self.take(",")
            self.need("=")
            c.define(n, pos, kind="inline", params=ps, expr=self.expr())
            self.need(";")
            return
        if self.take("io"):
            n = self.name()
            self.need("@")
            c.define(n, pos, kind="io", at=self.expr())
            self.need(";")
            return
        if self.take("mem"):
            n = self.name()
            self.need("@")
            at = self.expr()
            self.need("[")
            size = self.expr()
            self.need("]")
            self.need(";")
            c.define(n, pos, kind="mem", at=at, size=size)
            return
        if self.take("table"):
            n, fields = self.name(), None
            if self.take("{"):
                fields = self.names("}")
            self.need("=")
            self.need("{")
            items = []
            while not self.peek("}"):
                items.append(self.expr())
                if not self.take(","):
                    break
            self.need("}")
            self.need(";")
            c.define(n, pos, kind="table", items=items, fields=fields)
            return
        persist = self.take("persist")
        if self.take("var"):
            while True:
                p, n = self.tok[2], self.name()
                size, init = None, None
                if self.take("["):
                    size = self.expr()
                    self.need("]")
                if self.take("="):
                    if self.take("{"):
                        init = []
                        while not self.peek("}"):
                            init.append(self.expr())
                            if not self.take(","):
                                break
                        self.need("}")
                    else:
                        init = [self.expr()]
                c.define(n, p, kind="array" if size is not None else "var", size=size, init=init, persist=persist)
                if not self.take(","):
                    break
            self.need(";")
            return
        if self.take("record"):
            n, at, stride = self.name(), None, None
            if self.take("@"):
                at = self.expr()
            self.need("[")
            size = self.expr()
            self.need("]")
            if self.take("stride"):
                stride = self.expr()
            self.need("{")
            fields = self.names("}")
            self.take(";")
            c.define(n, pos, kind="record", at=at, size=size, stride=stride, fields=fields, persist=persist)
            return
        if self.take("func"):
            n = self.name()
            self.need("(")
            ps = self.names(")")
            body = self.block()
            c.define(n, pos, kind="func", params=ps, body=body)
            return
        fail(pos, f"expected a declaration before '{self.tok[1]}'")

    def names(self, end):
        out = []
        while not self.take(end):
            out.append(self.name())
            if not self.take(",") and not self.peek(end):
                fail(self.tok[2], f"expected ',' or '{end}'")
        return out

    # statements
    def block(self):
        pos = self.tok[2]
        self.need("{")
        out = []
        while not self.take("}"):
            if self.tok[0] == "end":
                fail(pos, "this block is never closed")
            out.append(self.stmt())
        return Node("block", pos, out)

    def stmt(self):
        pos = self.tok[2]
        if self.peek("{"):
            return self.block()
        if self.take(";"):
            return Node("block", pos, [])
        if self.take("var"):
            out = []
            while True:
                p, n = self.tok[2], self.name()
                out.append(Node("local", p, n, self.expr() if self.take("=") else None))
                if not self.take(","):
                    break
            self.need(";")
            return out[0] if len(out) == 1 else Node("locals", pos, out)
        if self.take("if"):
            self.need("(")
            e = self.expr()
            self.need(")")
            a = self.stmt()
            return Node("if", pos, e, a, self.stmt() if self.take("else") else None)
        if self.take("while"):
            self.need("(")
            e = self.expr()
            self.need(")")
            return Node("while", pos, e, self.stmt())
        if self.take("do"):
            b = self.stmt()
            self.need("while")
            self.need("(")
            e = self.expr()
            self.need(")")
            self.need(";")
            return Node("do", pos, e, b)
        if self.take("for"):
            self.need("(")
            init = None
            if not self.take(";"):
                init = self.stmt() if self.peek("var") else self.simple(";")
            cond = None if self.peek(";") else self.expr()
            self.need(";")
            step = None if self.peek(")") else self.simple(None)
            self.need(")")
            return Node("for", pos, init, cond, step, self.stmt())
        if self.take("switch"):
            self.need("(")
            e = self.expr()
            self.need(")")
            self.need("{")
            cases = []
            while not self.take("}"):
                if self.take("default"):
                    vals = None
                else:
                    self.need("case")
                    vals = [self.expr()]
                    while self.take(","):
                        vals.append(self.expr())
                self.need(":")
                p, body = self.tok[2], []
                while not (self.peek("case") or self.peek("default") or self.peek("}")):
                    body.append(self.stmt())
                cases.append((vals, Node("block", p, body)))
            return Node("switch", pos, e, cases)
        if self.take("lock"):
            return Node("lock", pos, self.block())
        if self.take("break"):
            self.need(";")
            return Node("break", pos)
        if self.take("continue"):
            self.need(";")
            return Node("continue", pos)
        if self.take("return"):
            e = None if self.peek(";") else self.expr()
            self.need(";")
            return Node("return", pos, e)
        return self.simple(";")

    def simple(self, end):
        """Assignment, ++, -- or a call."""
        pos, e = self.tok[2], self.expr()
        k, s, p = self.tok
        if k == "op" and s in ASSIGN:
            self.i += 1
            n = Node("assign", pos, s[:-1], e, self.expr())
        elif k == "op" and s in ("++", "--"):
            self.i += 1
            n = Node("assign", pos, s[0], e, Node("num", p, 1))
        else:
            n = Node("expr", pos, e)
        if n.k == "assign" and e.k not in ("name", "index", "field"):
            fail(pos, "this cannot be assigned to")
        if end:
            self.need(end)
        return n

    # expressions
    def expr(self):
        pos, c = self.tok[2], self.binary(0)
        if self.take("?"):
            a = self.expr()
            self.need(":")
            return Node("tern", pos, c, a, self.expr())
        return c

    def binary(self, level):
        if level == len(PREC):
            return self.unary()
        a = self.binary(level + 1)
        while self.tok[0] == "op" and self.tok[1] in PREC[level]:
            op, pos = self.tok[1], self.tok[2]
            self.i += 1
            a = Node("bin", pos, op, a, self.binary(level + 1))
        return a

    def unary(self):
        k, s, pos = self.tok
        if k == "op" and s in "-~!+&" and s:
            self.i += 1
            if s == "&":
                return Node("name", pos, self.name())
            e = self.unary()
            return e if s == "+" else Node("un", pos, s, e)
        return self.postfix()

    def postfix(self):
        k, s, pos = self.tok
        self.i += 1
        if k == "num":
            s = s.replace("_", "")
            v = int(s, 0) if s[:2] in ("0x", "0b") else int(s)
            if v > M16:
                fail(pos, "number does not fit into 16 bits")
            return Node("num", pos, v)
        if k == "str":
            return Node("str", pos, unescape(s[1:-1], pos))
        if k == "chr":
            t = unescape(s[1:-1], pos)
            return Node("chr", pos, t)
        if k == "op" and s == "(":
            e = self.expr()
            self.need(")")
            return e
        if k != "name":
            fail(pos, f"expected an expression before '{s}'")
        if self.take("("):
            args = []
            while not self.take(")"):
                args.append(self.expr())
                if not self.take(",") and not self.peek(")"):
                    fail(self.tok[2], "expected ',' or ')'")
            if s == "T":
                if len(args) != 2 or any(a.k != "str" for a in args):
                    fail(pos, 'T("English", "Chinese") needs two strings')
                return args[self.comp.lang]
            return Node("call", pos, s, args)
        if self.take("["):
            i = self.expr()
            self.need("]")
            if self.take("."):
                return Node("field", pos, s, i, self.name())
            return Node("index", pos, s, i)
        return Node("name", pos, s)


def unescape(s, pos):
    """Text with style changes as private characters U+E000 + n."""
    out, i = [], 0
    while i < len(s):
        if s[i] == "\\":
            c = s[i + 1]
            if c == "s":
                if i + 2 >= len(s) or s[i + 2] not in "0123456789ABCDEF":
                    fail(pos, "\\s needs a style digit 0..F")
                out.append(chr(0xE000 + int(s[i + 2], 16)))
                i += 3
                continue
            if c not in ESC:
                fail(pos, f"unknown escape \\{c}")
            out.append(ESC[c])
            i += 2
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


# ------------------------------------------------------------- built-in functions
BUILTIN = {  # name: (number of arguments, instruction, gives a value)
    "wait": (1, "WAIT", 0), "halt": (0, "HALT", 0), "tid": (0, "TID", 1), "now": (0, "NOW", 1), "kill": (1, "KILL", 0), "alive": (1, "TLIVE", 1),
    "rnd": (0, "RND", 1), "rndn": (1, "RNDN", 1), "hash": (2, "HASH", 1), "noise": (2, "NOISE", 1), "sin8": (1, "SIN8", 1), "min": (2, "MINS", 1),
    "max": (2, "MAXS", 1), "abs": (1, "ABS", 1), "sgn": (1, "SGN", 1), "neg": (1, "NEG", 1), "mulq8": (2, "MULQ8", 1), "mulh": (2, "MULH", 1),
    "ltu": (2, "LTU", 1), "geu": (2, "GEU", 1), "sxt8": (1, "SXT8", 1), "swapb": (1, "SWAPB", 1), "ldc": (1, "LDC", 1), "dbg": (1, "DBG", 0),
}
SPECIAL = {"spawn", "call", "cos8", "lo", "hi", "peek", "poke", "len", "addr", "lang", "pairs", "reboot", "save_id", "save_len"}
PAIR0 = 0x90  # text bytes from here on stand for two others, see Compiler.pack()
BINOP = {"+": "ADD", "-": "SUB", "*": "MUL", "/": "DIVU", "%": "MODU", "&": "AND", "|": "OR", "^": "XOR", "<<": "SHL", ">>": "SAR", ">>>": "SHR",
         "==": "EQ", "!=": "NE", "<": "LTS", "<=": "LES", ">": "GTS", ">=": "GES"}
NEGATED = {"==": "!=", "!=": "==", "<": ">=", ">=": "<", ">": "<=", "<=": ">"}
FOLD = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b, "/": lambda a, b: (a & M16) // (b & M16) if b & M16 else M16,
        "%": lambda a, b: (a & M16) % (b & M16) if b & M16 else a, "&": lambda a, b: a & b, "|": lambda a, b: a | b, "^": lambda a, b: a ^ b,
        "<<": lambda a, b: a << (b & 15), ">>": lambda a, b: s16(a) >> (b & 15), ">>>": lambda a, b: (a & M16) >> (b & 15),
        "==": lambda a, b: int((a ^ b) & M16 == 0), "!=": lambda a, b: int((a ^ b) & M16 != 0), "<": lambda a, b: int(s16(a) < s16(b)),
        "<=": lambda a, b: int(s16(a) <= s16(b)), ">": lambda a, b: int(s16(a) > s16(b)), ">=": lambda a, b: int(s16(a) >= s16(b)),
        "&&": lambda a, b: int(bool(a) and bool(b)), "||": lambda a, b: int(bool(a) or bool(b))}


# ---------------------------------------------------------------------- compiler
class Compiler:
    def __init__(self, root, lang=1, code_words=20480, compact=True):
        self.root, self.lang, self.code_words, self.compact = root, lang, code_words, compact
        self.nest = 3                       # how deep shared pieces may call each other
        self.shared = []
        self.sym, self.files, self.glyphs, self.busy = {}, [], {}, set()
        self.funcs, self.strings, self.pairs = {}, {}, []
        self.sym["PAIR0"] = dict(kind="const", value=PAIR0, pos=("built-in", 0), name="PAIR0")
        self.warnings = []

    def include(self, name):
        if name not in self.files:
            self.files.append(name)
            Parser(self, name).file()

    def define(self, name, pos, **d):
        if name in self.sym:
            fail(pos, f"'{name}' is already defined at {self.sym[name]['pos'][0]}:{self.sym[name]['pos'][1]}")
        if name in BUILTIN or name in SPECIAL or name == "T":
            fail(pos, f"'{name}' is a built-in function")
        d["pos"], d["name"] = pos, name
        self.sym[name] = d

    # ---------------------------------------------------------------- constants
    def const(self, e):
        """Value of a compile-time expression or None."""
        k = e.k
        if k == "num":
            return e.a & M16
        if k == "chr":
            return self.glyph(e.a, e.pos)
        if k == "name":
            d = self.sym.get(e.a)
            if d and d["kind"] == "const":
                if "value" not in d:
                    if e.a in self.busy:
                        fail(e.pos, f"'{e.a}' is defined by itself")
                    self.busy.add(e.a)
                    d["value"] = self.must(d["expr"], f"the value of '{e.a}'")
                    self.busy.discard(e.a)
                return d["value"]
            return None
        if k == "un":
            v = self.const(e.b)
            return None if v is None else {"-": -v, "~": ~v, "!": int(v == 0)}[e.a] & M16
        if k == "bin":
            a = self.const(e.b)
            if e.a == "&&" and a == 0:
                return 0
            if e.a == "||" and a:
                return 1
            b = self.const(e.c)
            return None if a is None or b is None else FOLD[e.a](a, b) & M16
        if k == "tern":
            c = self.const(e.a)
            return None if c is None else self.const(e.b if c else e.c)
        if k == "call":
            if e.a == "len" and len(e.b) == 1 and e.b[0].k == "name":
                d = self.sym.get(e.b[0].a)
                if d and d["kind"] in ("array", "record", "mem"):
                    return self.must(d["size"], "the size")
                if d and d["kind"] == "table":
                    return len(d["items"]) // len(d["fields"] or [0])
                fail(e.pos, "len() needs an array, a record or a table")
            if e.a == "lang":
                return self.lang
            if e.a == "addr" and len(e.b) == 1:
                return self.address(e.b[0])
            d = self.sym.get(e.a)
            if d and d["kind"] == "inline":
                return self.const(self.expand(e))
            if e.a in ("min", "max") and len(e.b) == 2:
                v = [self.const(x) for x in e.b]
                return None if None in v else (min if e.a == "min" else max)(s16(v[0]), s16(v[1])) & M16
            if e.a in ("sin8", "cos8") and len(e.b) == 1:
                v = self.const(e.b[0])
                return None if v is None else isa.SIN_TABLE[(v + (64 if e.a == "cos8" else 0)) & 255] & M16
        return None

    def must(self, e, what):
        v = self.const(e)
        if v is None:
            fail(e.pos, f"{what} must be a constant")
        return v

    def address(self, e):
        """Data-space address of a global, or None if it depends on run-time values."""
        d = self.sym.get(e.a) if e.k in ("name", "index", "field") else None
        if not d or d["kind"] not in ("var", "array", "record", "io", "mem"):
            fail(e.pos, "this has no address in data memory")
        base = self.base(d)
        if e.k == "name":
            return base
        i = self.const(e.b)
        if i is None:
            return None
        if e.k == "index":
            return (base + i) & M16
        return (base + i * self.stride(d) + self.field(d, e.c, e.pos)) & M16

    def base(self, d):
        if d.get("at") is not None:
            if "base" not in d:
                d["base"] = self.must(d["at"], "the address")
            return d["base"]
        if "base" not in d:
            fail(d["pos"], f"'{d['name']}' has no address yet")
        return d["base"]

    def stride(self, d):
        return self.must(d["stride"], "the stride") if d.get("stride") is not None else len(d["fields"])

    def field(self, d, f, pos):
        if not d.get("fields") or f not in d["fields"]:
            fail(pos, f"'{d['name']}' has no field '{f}'")
        return d["fields"].index(f)

    def expand(self, e):
        """Inline macro call -> expression with the arguments put in."""
        d = self.sym[e.a]
        if len(e.b) != len(d["params"]):
            fail(e.pos, f"'{e.a}' needs {len(d['params'])} arguments")
        env = dict(zip(d["params"], e.b))

        def sub(n):
            if not isinstance(n, Node):
                return [sub(x) for x in n] if isinstance(n, list) else n
            if n.k == "name" and n.a in env:
                return env[n.a]
            r = Node(n.k, e.pos, n.a, sub(n.b), sub(n.c), sub(n.d))
            if n.k in ("un", "bin", "call", "index", "field", "num", "str", "chr", "name"):
                return r
            r.a = sub(n.a)
            return r
        return sub(d["expr"])

    # --------------------------------------------------------------------- text
    def glyph(self, ch, pos):
        o = ord(ch)
        if 0x20 <= o <= 0x7E:
            return o
        if ch not in self.glyphs:
            if o > 0xFFFF:
                fail(pos, f"{ch!r} is outside the 16-bit code points")
            wide = unicodedata.east_asian_width(ch) in "WF"
            used = {c for c in self.glyphs.values() if (c >= 256) == wide}
            code = (256 if wide else 128) + len(used)
            if code >= (128 + CP_CODES if wide else 256):
                fail(pos, "too many different characters")
            self.glyphs[ch] = code
        return self.glyphs[ch]

    def encode(self, s, pos):
        """Bytes of a string without the 0 at its end. 256 is added to the second byte of a wide character, which is not text by itself."""
        b = []
        for ch in s:
            o = ord(ch)
            if ch == "\n":
                b.append(10)
            elif 0xE000 <= o < 0xE010:
                b.append(o - 0xE000 + 0x10)
            else:
                g = self.glyph(ch, pos)
                b += [g] if g < 256 else [g >> 8, 256 + (g & 255)]
        return b

    def pack(self, strs):
        """Codes the most frequent pairs of bytes as one byte, PAIR0 and up; the table of the pairs is self.pairs. The first of a pair is
        always a plain byte, only the second may be a code again, so whoever reads the text has to remember just one byte.
        The end of a string, '@' (it switches to another string) and a second byte that is 0 never become part of a pair."""
        self.pairs = []
        while len(self.pairs) < 256 - PAIR0:
            count = {}
            for t in strs:
                last = None
                for i in range(len(t) - 1):
                    p = (t[i], t[i + 1])
                    if p[0] >= PAIR0 or p[0] == 64 or p[1] == 256 or last == (i - 1, p):
                        last = None
                        continue
                    count[p] = count.get(p, 0) + 1
                    last = (i, p)
            best = max(count, key=lambda p: (count[p], p), default=None)
            if best is None or count[best] < 4:
                break
            code = PAIR0 + len(self.pairs)
            self.pairs.append((best[0] | (best[1] & 255) << 8))
            for t in strs:
                i = 0
                while i < len(t) - 1:
                    if (t[i], t[i + 1]) == best:
                        t[i:i + 2] = [code]
                    i += 1

    @staticmethod
    def words(t):
        b = [x & 255 for x in t] + ([0, 0] if len(t) % 2 == 0 else [0])
        return [b[i] | b[i + 1] << 8 for i in range(0, len(b), 2)]

    # -------------------------------------------------------------- reachability
    def walk(self, n, fn):
        if isinstance(n, Node):
            fn(n)
            for x in (n.a, n.b, n.c, n.d):
                self.walk(x, fn)
        elif isinstance(n, (list, tuple)):
            for x in n:
                self.walk(x, fn)

    def uses(self, d):
        """Everything a function or table mentions, with macros expanded."""
        if "uses" in d:
            return d["uses"]
        names, strs, spawns, calls, waits, writes, pairs = set(), [], [], [], [False], set(), [False]

        def visit(n):
            if n.k == "str":
                strs.append(n)
            elif n.k in ("name", "index", "field"):
                names.add(n.a)
            elif n.k == "assign":
                writes.add(n.b.a)
            elif n.k == "call":
                s = self.sym.get(n.a)
                if s and s["kind"] == "inline":
                    self.walk(self.expand(n), visit)
                elif s:
                    names.add(n.a)
                    calls.append(n.a)
                elif n.a == "wait":
                    waits[0] = True
                elif n.a == "pairs":
                    pairs[0] = True
                elif n.a == "spawn" and len(n.b) == 3 and n.b[1].k == "name":
                    spawns.append((n.b[1].a, self.const(n.b[0]) is not None))
                elif n.a == "call" and n.b:
                    calls.append(self.targets(n.b[0], len(n.b) - 1))
        self.walk(d["body"] if d["kind"] == "func" else d["items"], visit)
        d["uses"] = dict(names=names, strs=strs, spawns=spawns, calls=calls, waits=waits[0], writes=writes, pairs=pairs[0])
        return d["uses"]

    def targets(self, e, n):
        """Functions a call(...) with n arguments may reach: those of the table it indexes; for a variable those with n parameters that
        are used as values inside functions; for anything else all with n parameters whose address is taken."""
        if e.k in ("index", "field") and self.sym.get(e.a, {}).get("kind") == "table":
            d = self.sym[e.a]
            items = d["items"]
            if e.k == "field":
                w = len(d["fields"])
                items = items[self.field(d, e.c, e.pos)::w]
            return ("table", tuple(sorted({i.a for i in items if i.k == "name" and self.sym.get(i.a, {}).get("kind") == "func"})))
        return ("var" if e.k == "name" else "any", n)

    def reached(self, c):
        if c[0] == "table":
            return set(c[1])
        return {f for f in (self.passed if c[0] == "var" else self.taken) if len(self.sym[f]["params"]) == c[1]}

    def reach(self):
        live, todo = [], ["main"]
        if self.sym.get("main", {}).get("kind") != "func":
            fail(None, "there is no main() function")
        seen = set(todo)
        while todo:
            n = todo.pop(0)
            d = self.sym[n]
            live.append(n)
            if d["kind"] not in ("func", "table"):
                continue
            for m in sorted(self.uses(d)["names"]):
                if m in self.sym and m not in seen:
                    seen.add(m)
                    todo.append(m)
        return live

    # ---------------------------------------------------------------------- main
    def compile(self, main):
        self.include(main)
        live = self.reach()
        self.live = live
        self.packed = any(self.uses(self.sym[n])["pairs"] for n in live if self.sym[n]["kind"] == "func")
        if self.packed:                     # narrow symbols of the text get the codes below PAIR0
            for n in live:
                for s in self.uses(self.sym[n])["strs"] if self.sym[n]["kind"] in ("func", "table") else []:
                    for ch in s.a:
                        if ord(ch) > 126 and not 0xE000 <= ord(ch) < 0xE010 and PAIR0 <= self.glyph(ch, s.pos) < 256:
                            fail(s.pos, "too many different narrow symbols in the text")
        # data memory: the save image first
        addr, words = 0, []
        for persist in (True, False):
            if not persist:
                if addr > SAVE_WORDS:
                    fail(None, f"persist variables need {addr} words, the save image has {SAVE_WORDS}")
                self.save_words = addr
                addr = SAVE_WORDS if addr else 0
            for n, d in self.sym.items():
                if d["kind"] in ("var", "array", "record") and d.get("at") is None and bool(d["persist"]) == persist and (persist or n in live):
                    size = 1 if d["kind"] == "var" else self.must(d["size"], "the size") * (len(d["fields"]) if d["kind"] == "record" else 1)
                    d["base"], d["words"] = addr, size
                    for i, e in enumerate(d.get("init") or []):
                        if i >= size:
                            fail(d["pos"], "too many initial values")
                        v = self.must(e, "an initial value")
                        if v:
                            words.append((addr + i, v))
                    addr += size
        if addr > DATA_WORDS:
            fail(None, f"{addr} words of variables, the data memory has {DATA_WORDS}")
        self.data_words, self.init = addr, words

        # Constants fill what the variables leave free in the data memory: a table there costs one instruction less per access.
        # The other tables follow address 0 (a jump to the start-up code), so that ADDI can reach them.
        pc = 1
        self.tables = [n for n in live if self.sym[n]["kind"] == "table"]
        self.data = [0] * DATA_WORDS
        reads = self.table_reads(live)
        for n in sorted(self.tables, key=lambda n: (-reads.get(n, 0) / len(self.sym[n]["items"]), n)):
            d = self.sym[n]
            if d["fields"] and len(d["items"]) % len(d["fields"]):
                fail(d["pos"], f"{len(d['items'])} values do not fill rows of {len(d['fields'])}")
            if reads.get(n) and addr + len(d["items"]) <= DATA_WORDS:
                d["ram"], d["base_pc"] = addr, isa.LDC_DATA + addr
                addr += len(d["items"])
        for n in self.tables:
            d = self.sym[n]
            if "ram" not in d:
                d["base_pc"] = pc
                pc += len(d["items"])
        self.init_pc = pc
        pc += 2 * len(words)
        self.analyse(live)
        for n in live:
            if self.sym[n]["kind"] == "func":
                self.funcs[n] = Function(self, self.sym[n])
        self.funcs["__start"] = StartUp(self)
        order = ["__start"] + [n for n in live if n in self.funcs]
        self.overlay(order)
        self.shared = []
        if self.compact:
            self.factor(order)
        self.where, self.code_start = {}, pc
        order += self.shared
        size = {n: self.funcs[n].place(0) for n in order}
        rest, order, edge = order, [], isa.SEGMENT
        while rest:                                            # no function may lie across a multiple of 16K words
            room = edge - pc
            n = next((n for n in rest if size[n] <= room), None)
            if n is None:
                pc, edge = edge, edge + isa.SEGMENT
                continue
            rest.remove(n)
            order.append(n)
            self.where[n] = pc
            pc = self.funcs[n].place(pc)
        self.code_end = pc
        self.str_pc, text = {}, {}
        for n in order + self.tables:
            for s in (self.funcs[n].strings if n in self.funcs else self.uses(self.sym[n])["strs"]):
                if s.a not in text:
                    text[s.a] = self.encode(s.a, s.pos)
        if self.packed:
            self.pack(list(text.values()))
        self.strings = {s: self.words(t) for s, t in text.items()}
        self.spare, spare = [0] * isa.SPARE_WORDS, 0            # text goes to the data memory, the spare bits of the picture memory, the code memory
        for s, ws in sorted([(None, self.pairs)] + list(self.strings.items()), key=lambda x: (x[0] is not None, -len(x[1]))):
            if addr + len(ws) <= DATA_WORDS:
                self.str_pc[s] = isa.LDC_DATA + addr
                addr += len(ws)
            elif spare + len(ws) <= isa.SPARE_WORDS:
                self.str_pc[s] = isa.LDC_SPARE + spare
                spare += len(ws)
            else:
                self.str_pc[s] = pc
                pc += len(ws)
        self.total, self.data_used, self.spare_used = pc, addr, spare
        self.link(order)
        return self

    def table_reads(self, live):
        """How often TABLE[...] or TABLE[...].field stands in the program."""
        count = {}

        def visit(n):
            if n.k in ("index", "field") and self.sym.get(n.a, {}).get("kind") == "table":
                count[n.a] = count.get(n.a, 0) + 1
            if n.k == "call" and self.sym.get(n.a, {}).get("kind") == "inline":
                self.walk(self.expand(n), visit)
        for n in live:
            if self.sym[n]["kind"] == "func":
                self.walk(self.sym[n]["body"], visit)
        return count

    # ------------------------------------------------------------- shared pieces
    def factor(self, order):
        """Pieces of straight code that occur several times become small functions of their own (procedural abstraction). It works on the
        final thread-local addresses, so that pieces of different functions can be the same."""
        level = {}                                          # of a shared piece: how deep others nest in it
        key, text = {}, []

        def intern(i, f):
            op, arg = i[0], i[1]
            if op in ("LDL", "STL", "TEE"):
                arg = f.base + arg
            elif op in ("INCL", "SETL"):
                arg = (f.base + arg[0], arg[1])
            k = (op, arg)
            if k not in key:
                key[k] = len(text)
                text.append([op, arg, i[2]])
            return key[k]

        def words(s):
            """memory that a piece takes inside a function"""
            n = len(s)
            return n - (n > 1 and text[s[-1]][0] == "RET" and text[s[-2]][0] in isa.ALU and text[s[-2]][0] != "CALLI")

        def cost(s):
            """memory that it takes as a function"""
            last = text[s[-1]][0]
            return words(s) + (last not in ("RET", "CALL", "TAIL") and (last not in isa.ALU or last == "CALLI"))

        def depth(s):
            return 1 + max([level.get(text[t][1], 0) for t in s if text[t][0] in ("CALL", "TAIL")] + [0])
        for turn in range(12):
            runs = []                                       # [function, index of the first instruction, numbers]
            for n in order + self.shared:
                f, cur, first = self.funcs[n], [], 0
                for k, i in enumerate(f.code + [["label", 0, None]]):
                    if i[0] in ("label", "JMP", "JZ", "JNZ", "HALT"):
                        if len(cur) > 1:
                            runs.append((n, first, cur))
                        cur = []
                        continue
                    if not cur:
                        first = k
                    cur.append(intern(i, f))
                    if i[0] in ("RET", "TAIL"):
                        runs.append((n, first, cur))
                        cur = []
            found, places = [], {}
            for r, (n, first, s) in enumerate(runs):
                for k in range(len(s) - 1):
                    places.setdefault((s[k], s[k + 1]), []).append((r, k))
            size = 2
            while places and size < 30:
                places = {s: p for s, p in places.items() if len(p) > 1}
                for s, p in places.items():
                    gain = len(p) * (words(s) - 1) - cost(s)
                    if gain > 0 and depth(s) <= self.nest:
                        found.append((gain, s, p))
                longer = {}
                for s, p in places.items():
                    for r, k in p:
                        t = runs[r][2]
                        if k + size < len(t):
                            longer.setdefault(s + (t[k + size],), []).append((r, k))
                places, size = longer, size + 1
            found.sort(key=lambda x: (-x[0], x[1]))
            taken, edits, won = {}, {}, 0
            for _, s, p in found:
                free, end = [], {}
                for r, k in p:
                    if k >= end.get(r, 0) and not any(j in taken.get(r, ()) for j in range(k, k + len(s))):
                        free.append((r, k))
                        end[r] = k + len(s)
                gain = len(free) * (words(s) - 1) - cost(s)
                if gain < 1:
                    continue
                won += gain
                name = f"_{len(self.shared)}"
                self.funcs[name] = Shared(self, name, [list(text[t]) for t in s])
                level[name] = depth(s)
                self.shared.append(name)
                for r, k in free:
                    taken.setdefault(r, set()).update(range(k, k + len(s)))
                    edits.setdefault(runs[r][0], []).append((runs[r][1] + k, len(s), name))
            for n, es in edits.items():
                f = self.funcs[n]
                for at, k, name in sorted(es, reverse=True):
                    last = f.code[at + k - 1]
                    f.code[at:at + k] = [["TAIL" if last[0] in ("RET", "TAIL") else "CALL", name, f.code[at][2]]]
                    if f.code[at][0] == "CALL" and at + 1 < len(f.code) and f.code[at + 1][0] == "RET":
                        f.code[at:at + 2] = [["TAIL", name, f.code[at][2]]]
            if won < 2:
                break
        # a piece may have become unused when a longer one took its place
        while True:
            used = {i[1] for n in order + self.shared for i in self.funcs[n].code if i[0] in ("CALL", "TAIL")}
            gone = [n for n in self.shared if n not in used]
            if not gone:
                break
            self.shared = [n for n in self.shared if n in used]
        state, topo = set(), []

        def visit(n):
            if n not in state:
                state.add(n)
                for m in sorted(self.funcs[n].callees()):
                    visit(m)
                topo.append(n)
        for n in order:
            visit(n)
        for n in topo:
            self.funcs[n].measure()
        self.stacks()

    # ------------------------------------------------- threads, locks, voidness
    def analyse(self, live):
        fns = [n for n in live if self.sym[n]["kind"] == "func"]
        entries, times = {"main": 1}, {"main": True}
        taken, passed = set(), set()
        for n in live:
            d = self.sym[n]
            if d["kind"] == "table":
                taken |= {i.a for i in d["items"] if i.k == "name" and self.sym.get(i.a, {}).get("kind") == "func"}
            elif d["kind"] == "func":
                for t, fixed in self.uses(d)["spawns"]:
                    entries[t] = entries.get(t, 0) + 1
                    times[t] = times.get(t, True) and fixed
                self.collect_taken(d, passed)
        taken |= passed
        self.taken, self.passed = taken, passed
        self.callees = {n: self.resolve(n) for n in fns}
        # which threads can write a global: one single thread needs no lock
        reach = {}
        for e in entries:
            seen, todo = {e}, [e]
            while todo:
                for m in self.callees.get(todo.pop(), ()):
                    if m not in seen:
                        seen.add(m)
                        todo.append(m)
            reach[e] = seen
        writers = {}
        for e, seen in reach.items():
            for n in seen:
                for g in self.uses(self.sym[n])["writes"]:
                    writers.setdefault(g, set()).add(e)
        self.contested = {g for g, w in writers.items() if len(w) > 1 or entries[next(iter(w))] > 1 or not times[next(iter(w))]}
        self.entries = entries
        # functions that may sleep
        self.sleeps = {n for n in fns if self.uses(self.sym[n])["waits"]}
        while True:
            more = {n for n in fns if n not in self.sleeps and self.callees[n] & self.sleeps}
            if not more:
                break
            self.sleeps |= more
        # functions with `return expression` give a value; so do all that are called through tables
        for n in fns:
            d, gives, nothing = self.sym[n], [], []
            self.walk(d["body"], lambda x: (gives if x.a is not None else nothing).append(x) if x.k == "return" else None)
            d["value"] = bool(gives) or n in taken

    def collect_taken(self, d, taken):
        def visit(n):
            if n.k == "name" and self.sym.get(n.a, {}).get("kind") == "func":
                taken.add(n.a)
            if n.k == "call" and n.a == "spawn" and len(n.b) == 3 and n.b[1].k == "name":
                hidden.append(n.b[1].a)
            if n.k == "call" and self.sym.get(n.a, {}).get("kind") == "inline":
                self.walk(self.expand(n), visit)
        hidden = []
        before = set(taken)
        self.walk(d["body"], visit)
        count = {}

        def tally(n):
            if n.k == "name":
                count[n.a] = count.get(n.a, 0) + 1
        self.walk(d["body"], tally)
        for h in hidden:                                 # only mentioned as the start of a thread
            if h not in before and count.get(h, 0) <= hidden.count(h):
                taken.discard(h)

    def resolve(self, n):
        out = set()
        for c in self.uses(self.sym[n])["calls"]:
            if isinstance(c, tuple):
                out |= self.reached(c)
            elif self.sym[c]["kind"] == "func":
                out.add(c)
        return out

    # ------------------------------------------- overlay of thread-local words
    def overlay(self, order):
        """Callee frames start behind the frames of all callers; also checks stacks and recursion."""
        state, topo = {}, []

        def visit(n, path):
            if state.get(n) == 1:
                fail(self.sym[n]["pos"], "recursion is not possible: " + " -> ".join(path[path.index(n):] + [n]))
            if state.get(n) == 2:
                return
            state[n] = 1
            for m in sorted(self.funcs[n].callees()):
                visit(m, path + [n])
            state[n] = 2
            topo.append(n)
        for n in order:
            visit(n, [])
        for n in topo:                                   # callees first
            f = self.funcs[n]
            f.measure()
        base = {n: 0 for n in order}
        for n in reversed(topo):
            for m in self.funcs[n].callees():
                base[m] = max(base[m], base[n] + self.funcs[n].frame)
        self.max_tls = 0
        for n in order:
            f = self.funcs[n]
            f.base = base[n]
            if f.base + f.frame > isa.TLS_WORDS:
                fail(f.d["pos"], f"'{n}' needs local words {f.base}..{f.base + f.frame - 1}, a thread has {isa.TLS_WORDS}")
            self.max_tls = max(self.max_tls, f.base + f.frame)
        self.stacks()

    def stacks(self):
        self.max_ds = self.max_rs = 0
        for n in self.entries:
            f = self.funcs[n]
            ds = f.need + (0 if f.params else 1)
            if ds > isa.STACK_DEPTH:
                fail(f.d["pos"], f"thread '{n}' needs {ds} stack elements, there are {isa.STACK_DEPTH}: {self.deepest(n)}")
            if f.rneed > isa.RSTACK_DEPTH:
                fail(f.d["pos"], f"thread '{n}' nests {f.rneed} calls, {isa.RSTACK_DEPTH} are possible")
            self.max_ds, self.max_rs = max(self.max_ds, ds), max(self.max_rs, f.rneed)

    def deepest(self, n):
        out = [n]
        while self.funcs[n].deep:
            n = self.funcs[n].deep
            out.append(n)
        return " -> ".join(out)

    # ---------------------------------------------------------------------- link
    def resolve_ref(self, r):
        kind, name = r
        if kind == "func":
            return self.where[name]
        if kind == "str":
            return self.str_pc[name]
        if kind == "pairs":
            return self.str_pc[None] - PAIR0
        if kind == "save_len":
            return self.save_words
        if kind == "save_id":                                  # a saved game fits if the saved variables are the same
            return zlib.crc32(";".join(f"{n}:{d['words']}" for n, d in self.sym.items() if d.get("persist") and "words" in d).encode()) & 0xFFFF
        if kind == "table":
            return self.sym[name]["base_pc"]
        return self.init_pc

    def link(self, order):
        code = [0] * self.total
        self.lines = [None] * self.total
        code[0] = isa.enc_jmp(self.where["__start"])
        for n in self.tables:
            d = self.sym[n]
            for i, e in enumerate(d["items"]):
                if "ram" in d:
                    self.data[d["ram"] + i] = self.item(e)
                else:
                    code[d["base_pc"] + i] = self.item(e)
                    self.lines[d["base_pc"] + i] = e.pos
        for i, (a, v) in enumerate(self.init):
            code[self.init_pc + 2 * i], code[self.init_pc + 2 * i + 1] = a, v
        for n in order:
            self.funcs[n].emit(code, self.lines)
        for s, ws in [(None, self.pairs)] + list(self.strings.items()):
            a = self.str_pc[s]
            if a >= isa.LDC_DATA:
                self.data[a - isa.LDC_DATA:a - isa.LDC_DATA + len(ws)] = ws
            elif a >= isa.LDC_SPARE:
                self.spare[a - isa.LDC_SPARE:a - isa.LDC_SPARE + len(ws)] = ws
            else:
                code[a:a + len(ws)] = ws
        self.code = code
        if self.total > self.code_words:
            fail(None, f"the program needs {self.total} words of code memory, there are {self.code_words}")

    def item(self, e):
        v = self.const(e)
        if v is not None:
            return v
        if e.k == "str":
            return self.str_pc[e.a]
        if e.k == "name" and self.sym.get(e.a, {}).get("kind") == "func":
            return self.where[e.a]
        if e.k == "name" and self.sym.get(e.a, {}).get("kind") == "table":
            return self.sym[e.a]["base_pc"]
        fail(e.pos, "table entries must be constants, strings, tables or functions")

    # ------------------------------------------------------------------- outputs
    def write(self, memdir, builddir):
        os.makedirs(memdir, exist_ok=True)
        os.makedirs(builddir, exist_ok=True)
        code = self.code + [0] * (self.code_words - len(self.code))

        def put(name, vals, digits):
            with open(os.path.join(memdir, name), "w") as f:
                f.write("\n".join(f"{v:0{digits}x}" for v in vals) + "\n")
        for b in range((self.code_words + 4095) // 4096):
            put(f"code_b{b}.mem", code[b * 4096:b * 4096 + 4096], 5)
        put("data.mem", self.data, 4)
        # The picture memory has 36 bits per word and pictures use 32: the first digit of every line belongs to the compiler. Word a of the
        # spare memory is spread over line a of the four banks. The pictures always come from mem/, where tools/build_assets.py puts them, and
        # another folder gets the rest of them, too: whatever is in one folder belongs together.
        art = os.path.join(ROOT, "mem")
        if os.path.realpath(memdir) != os.path.realpath(art) and os.path.isdir(art):
            for name in sorted(os.listdir(art)):
                if name.endswith(".mem") and not name.startswith(("code_", "gfx_", "data.", "cptable.")):
                    shutil.copyfile(os.path.join(art, name), os.path.join(memdir, name))
        for b in range(4):
            name = f"gfx_b{b}.mem"
            src = os.path.join(art, name)
            pics = [int(x[-8:], 16) for x in open(src).read().split()] if os.path.exists(src) else [0] * (4096 if b < 3 else 2048)
            put(name, [(self.spare[i] >> 4 * b & 15 if i < isa.SPARE_WORDS else 0) << 32 | v for i, v in enumerate(pics)], 9)
        cp = [0x20] * CP_CODES
        for ch, c in self.glyphs.items():
            cp[c - 128] = ord(ch)
        put("cptable.mem", cp, 4)
        rev = {a: n for n, a in self.where.items()}
        with open(os.path.join(builddir, "game.lst"), "w", encoding="utf-8") as f:
            last = None
            for a in range(self.code_end):
                if a in rev:
                    fn = self.funcs[rev[a]]
                    f.write(f"\n{rev[a]}:   locals {fn.base}..{fn.base + fn.frame - 1}, stack {fn.need}\n")
                p = self.lines[a]
                w = isa.disasm(self.code[a]) if a == 0 or a >= self.init_pc + 2 * len(self.init) else f"data {self.code[a]:04X}"
                f.write(f"{a:04X} {self.code[a]:05X}  {w:<22}{'' if p == last or not p else f'; {p[0]}:{p[1]}'}\n")
                last = p
        syms = {n: dict(addr=d["base"], words=d.get("words", 1), fields=d.get("fields"), persist=bool(d.get("persist")))
                for n, d in self.sym.items() if d["kind"] in ("var", "array", "record") and "words" in d}
        consts = {n: d["value"] for n, d in self.sym.items() if d["kind"] == "const" and "value" in d}
        with open(os.path.join(builddir, "game.sym.json"), "w", encoding="utf-8") as f:
            json.dump(dict(vars=syms, consts=consts, funcs={n: [self.where[n], self.funcs[n].size] for n in self.where}, save_words=self.save_words,
                           glyphs={c: ch for ch, c in self.glyphs.items()}), f, ensure_ascii=False, indent=1)

    def report(self):
        st = sum(len(w) for s, w in self.strings.items()) + len(self.pairs)
        tb = sum(len(self.sym[n]["items"]) for n in self.tables)
        return (f"code {self.total} of {self.code_words} words, data {self.data_used} of {DATA_WORDS}, spare {self.spare_used} of {isa.SPARE_WORDS}: {self.code_end - self.where['__start']} instructions "
                f"({sum(self.funcs[n].size for n in self.shared)} in {len(self.shared)} shared pieces), {tb} tables, {st} text ({len(self.pairs)} pairs), {self.data_words} variables (saved {self.save_words} of {SAVE_WORDS}), locals {self.max_tls} of {isa.TLS_WORDS}, "
                f"stack {self.max_ds} of {isa.STACK_DEPTH}, calls {self.max_rs} of {isa.RSTACK_DEPTH}, "
                f"{len(self.glyphs)} special characters")


# --------------------------------------------------------------- code generation
# Instructions: [op, operand, pos]; labels: ["label", number]. Operand of LIT is a value or a reference (kind, name).
class Function:
    def __init__(self, comp, d):
        self.comp, self.d, self.params, self.takes = comp, d, d["params"], len(d["params"])
        self.value = d["value"]
        self.code, self.strings, self.scopes, self.loops = [], [], [{}], []
        self.nlabel, self.nslot, self.frame, self.locks = 0, 0, 0, 0
        self.pos = d["pos"]
        self.need = self.rneed = 0
        self.deep = None
        for p in self.params:
            self.new_local(p, d["pos"])
        for p in reversed(self.params):
            self.op("STL", self.scopes[0][p])
        self.block(d["body"])
        self.op("LIT", 0) if self.value else None
        self.op("RET")
        self.peephole()

    # emit helpers
    def op(self, name, arg=None):
        self.code.append([name, arg, self.pos])

    def label(self):
        self.nlabel += 1
        return self.nlabel

    def put(self, n):
        self.code.append(["label", n, self.pos])

    def new_local(self, name, pos):
        if name in self.scopes[-1]:
            fail(pos, f"'{name}' is already declared in this block")
        slot = self.temp()
        self.scopes[-1][name] = slot
        return slot

    def temp(self):
        self.nslot += 1
        self.frame = max(self.frame, self.nslot)
        return self.nslot - 1

    def find(self, name):
        for s in reversed(self.scopes):
            if name in s:
                return s[name]
        return None

    def const(self, e):
        """Constant value unless a local variable hides the name."""
        hidden = []

        def visit(n):
            if n.k == "name" and self.find(n.a) is not None:
                hidden.append(n)
        self.comp.walk(e, visit)
        return None if hidden else self.comp.const(e)

    # ---------------------------------------------------------------- statements
    def block(self, b):
        self.scopes.append({})
        keep = self.nslot
        for s in b.a:
            self.stmt(s)
        self.nslot = keep
        self.scopes.pop()

    def scoped(self, s):
        self.block(s if s.k == "block" else Node("block", s.pos, [s]))

    def stmt(self, s):
        self.pos = s.pos
        getattr(self, "do_" + s.k)(s)

    def do_block(self, s):
        self.block(s)

    def do_locals(self, s):
        for x in s.a:
            self.do_local(x)

    def do_local(self, s):
        self.expr(s.b) if s.b is not None else self.op("LIT", 0)
        self.op("STL", self.new_local(s.a, s.pos))

    def do_if(self, s):
        v = self.const(s.a)
        if v is not None:
            if v:
                self.scoped(s.b)
            elif s.c:
                self.scoped(s.c)
            return
        no, end = self.label(), self.label()
        self.branch(s.a, no, False)
        self.scoped(s.b)
        if s.c:
            self.op("JMP", end)
        self.put(no)
        if s.c:
            self.scoped(s.c)
            self.put(end)

    def loop(self, s, cond, body, step, test_first):
        top, cont, end = self.label(), self.label(), self.label()
        v = 1 if cond is None else self.const(cond)
        if v == 0 and test_first:
            return
        test = self.label()
        if test_first and v is None:
            self.op("JMP", test)
        self.put(top)
        self.loops.append((cont, end, self.locks))
        start = len(self.code)
        self.scoped(body)
        self.loops.pop()
        self.put(cont)
        if step:
            self.stmt(step)
        self.put(test)
        if v is None:
            self.pos = s.pos
            self.branch(cond, top, True)
        elif v:
            self.op("JMP", top)
            if not self.leaves(start, end):
                fail(s.pos, "this loop never ends and never sleeps: it needs a wait()")
        self.put(end)

    def leaves(self, start, end):
        """Does an endless loop sleep, return or break?"""
        for i in self.code[start:]:
            if i[0] in ("WAIT", "HALT", "RET", "CALLI") or (i[0] in ("JMP", "JZ") and i[1] == end) or (i[0] == "CALL" and i[1] in self.comp.sleeps):
                return True
        return False

    def do_while(self, s):
        self.loop(s, s.a, s.b, None, True)

    def do_do(self, s):
        self.loop(s, s.a, s.b, None, False)

    def do_for(self, s):
        self.scopes.append({})
        keep = self.nslot
        if s.a:
            self.stmt(s.a)
        self.loop(s, s.b, s.d, s.c, True)
        self.nslot = keep
        self.scopes.pop()

    def do_switch(self, s):
        keep, end = self.nslot, self.label()
        if s.a.k == "name" and self.find(s.a.a) is not None:
            slot = self.find(s.a.a)
        else:
            slot = self.temp()
            self.expr(s.a)
            self.op("STL", slot)
        default, seen = None, set()
        for vals, body in s.b:
            if vals is None:
                if default:
                    fail(body.pos, "two default cases")
                default = body
                continue
            nxt, hit = self.label(), self.label()
            for k, e in enumerate(vals):
                self.pos = e.pos
                v = self.const(e)
                if v is None:
                    fail(e.pos, "case values must be constants")
                if v in seen:
                    fail(e.pos, "this case value occurs twice")
                seen.add(v)
                self.op("LDL", slot)
                self.compare_const("==", v)
                if k + 1 < len(vals):
                    self.op("LNOT")
                    self.op("JZ", hit)
                else:
                    self.op("JZ", nxt)
            self.put(hit)
            self.scoped(body)
            self.op("JMP", end)
            self.put(nxt)
        if default:
            self.scoped(default)
        self.put(end)
        self.nslot = keep

    def do_lock(self, s):
        def visit(n):
            c = self.comp
            if n.k == "call" and (n.a == "wait" or n.a in c.sleeps):
                fail(n.pos, f"'{n.a}' may sleep, which is not allowed inside lock")
        self.comp.walk(s.a, visit)
        self.op("LOCK")
        self.locks += 1
        self.block(s.a)
        self.locks -= 1
        self.op("UNLK")

    def unlock(self, down_to):
        for _ in range(self.locks - down_to):
            self.op("UNLK")

    def do_break(self, s):
        if not self.loops:
            fail(s.pos, "break outside of a loop")
        self.unlock(self.loops[-1][2])
        self.op("JMP", self.loops[-1][1])

    def do_continue(self, s):
        if not self.loops:
            fail(s.pos, "continue outside of a loop")
        self.unlock(self.loops[-1][2])
        self.op("JMP", self.loops[-1][0])

    def do_return(self, s):
        if s.a is not None:
            self.expr(s.a)
        elif self.value:
            self.op("LIT", 0)
        self.unlock(0)
        self.op("RET")

    def do_expr(self, s):
        e = s.a
        if e.k == "call":
            if self.call(e):
                self.op("DROP")
            return
        if e.k == "tern":
            return self.do_if(Node("if", s.pos, e.a, Node("expr", s.pos, e.b), Node("expr", s.pos, e.c)))
        fail(s.pos, "this statement does nothing")

    def do_assign(self, s):
        op, dst, src = s.a, s.b, s.c
        slot = self.find(dst.a) if dst.k == "name" else None
        if slot is not None:
            v = self.const(src)
            if op in ("+", "-") and v is not None and -8 <= (d := s16(v if op == "+" else -v)) <= 7:
                self.op("INCL", (slot, d))
                return
            self.expr(Node("bin", s.pos, op, dst, src) if op else src)
            self.op("STL", slot)
            return
        d = self.comp.sym.get(dst.a)
        if not d:
            fail(dst.pos, f"'{dst.a}' is not defined")
        if d["kind"] in ("array", "record", "mem") and dst.k == "name" or d["kind"] not in ("var", "io", "array", "mem", "record"):
            fail(dst.pos, f"'{dst.a}' cannot be assigned to")
        if not op:
            self.expr(src)
            self.store(dst, d, self.place_of(dst, d))
            return
        # read - modify - write: other threads must not come between
        lock = d.get("at") is None and dst.a in self.comp.contested and not self.locks
        keep, simple = self.nslot, self.const(src) is not None or self.is_plain(src)
        tmp = None
        if not simple:
            tmp = self.temp()
            self.expr(src)
            self.op("STL", tmp)
        where = self.place_of(dst, d)
        if where[0] == "at" and not self.is_plain(where[2]):
            t = self.temp()
            self.expr(where[2])
            self.op("STL", t)
            where = (where[0], where[1], ("slot", t), where[3])
        if lock:
            self.op("LOCK")
        self.load(d, where)
        if tmp is None:
            self.binary_rhs(op, src)
        else:
            self.op("LDL", tmp)
            self.op(BINOP[op])
        self.store(dst, d, where)
        if lock:
            self.op("UNLK")
        self.nslot = keep

    def is_plain(self, e):
        """Cheap to evaluate twice and without side effects."""
        if isinstance(e, tuple):
            return True
        return self.const(e) is not None or (e.k == "name" and (self.find(e.a) is not None))

    # -------------------------------------------------------- memory operands
    def place_of(self, e, d):
        """("fixed", address) or ("at", base, index expression, scale); entity fields: ("ent", field, index)."""
        c = self.comp
        a = None if e.k == "name" else self.const(e.b)
        base = c.base(d)
        if e.k == "name":
            if d["kind"] not in ("var", "io"):
                fail(e.pos, f"'{e.a}' needs an index")
            return ("fixed", base)
        if e.k == "index":
            if d["kind"] not in ("array", "mem"):
                fail(e.pos, f"'{e.a}' is not an array")
            size = c.must(d["size"], "the size")
            if a is not None:
                if a >= size:
                    fail(e.pos, f"index {a} is outside '{e.a}[{size}]'")
                return ("fixed", base + a)
            return ("at", base, e.b, 1)
        if d["kind"] != "record":
            fail(e.pos, f"'{e.a}' is not a record")
        off, stride, size = c.field(d, e.c, e.pos), c.stride(d), c.must(d["size"], "the size")
        if a is not None:
            if a >= size:
                fail(e.pos, f"index {a} is outside '{e.a}[{size}]'")
            return ("fixed", base + a * stride + off)
        if base == 0x1000 and stride == 16:
            return ("at", None, e.b, off)
        return ("at", base + off, e.b, stride)

    def index(self, where):
        """Pushes the scaled index; returns the constant part of the address that fits into LDX/STX."""
        _, base, i, scale = where
        if isinstance(i, tuple):
            self.op("LDL", i[1])
        else:
            if base is not None and i.k == "bin" and i.a in "+-":            # grid[i + 1] -> base + 1
                k = self.const(i.c)
                if k is not None and 0 <= base + s16(k if i.a == "+" else -k) * scale < 0x2000 and base < 0x2000:
                    base, i = base + s16(k if i.a == "+" else -k) * scale, i.b
            self.expr(i)
        if scale != 1:
            self.binary_const("*", scale)
        if base >= 0x2000:
            self.op("LIT", base)
            self.op("ADD")
            return 0
        return base

    def load(self, d, where):
        if where[0] == "fixed":
            if where[1] < 0x2000:
                self.op("LDG", where[1])
            else:
                self.op("LIT", where[1])
                self.op("LDX", 0)
        elif where[1] is None:
            self.op("LDL", where[2][1]) if isinstance(where[2], tuple) else self.expr(where[2])
            self.op("LDE", where[3])
        else:
            self.op("LDX", self.index(where))

    def store(self, e, d, where):
        if where[0] == "fixed":
            if where[1] < 0x2000:
                self.op("STG", where[1])
            else:
                self.op("LIT", where[1])
                self.op("STX", 0)
        elif where[1] is None:
            self.op("LDL", where[2][1]) if isinstance(where[2], tuple) else self.expr(where[2])
            self.op("STE", where[3])
        else:
            self.op("STX", self.index(where))

    # -------------------------------------------------------------- expressions
    def expr(self, e):
        """Pushes exactly one value."""
        v = self.const(e)
        if v is not None:
            self.op("LIT", v)
            return
        self.pos = e.pos
        getattr(self, "ex_" + e.k)(e)

    def ex_num(self, e):
        self.op("LIT", e.a)

    def ex_str(self, e):
        self.strings.append(e)
        self.op("LIT", ("str", e.a))

    def ex_name(self, e):
        slot = self.find(e.a)
        if slot is not None:
            self.op("LDL", slot)
            return
        d = self.comp.sym.get(e.a)
        if not d:
            fail(e.pos, f"'{e.a}' is not defined")
        if d["kind"] == "func":
            self.op("LIT", ("func", e.a))
        elif d["kind"] == "table":
            self.op("LIT", ("table", e.a))
        elif d["kind"] == "inline":
            fail(e.pos, f"'{e.a}' needs arguments")
        else:
            self.load(d, self.place_of(e, d))

    def ex_index(self, e):
        d = self.comp.sym.get(e.a)
        if not d:
            fail(e.pos, f"'{e.a}' is not defined")
        if d["kind"] == "table":
            if d["fields"]:
                fail(e.pos, f"'{e.a}' needs a field name")
            return self.table(d, e.b, 1, 0)
        self.load(d, self.place_of(e, d))

    def ex_field(self, e):
        d = self.comp.sym.get(e.a)
        if not d:
            fail(e.pos, f"'{e.a}' is not defined")
        if d["kind"] == "table":
            return self.table(d, e.b, len(d["fields"] or []), self.comp.field(d, e.c, e.pos))
        self.load(d, self.place_of(e, d))

    def table(self, d, i, stride, off):
        a, n = self.const(i), len(d["items"])
        if a is not None:
            if a * stride + off >= n:
                fail(i.pos, f"index {a} is outside table '{d['name']}'")
            e = d["items"][a * stride + off]
            v = self.comp.const(e)
            if v is not None:
                self.op("LIT", v)
            elif "ram" in d:
                self.op("LDG", d["ram"] + a * stride + off)
            else:
                self.op("LIT", d["base_pc"] + a * stride + off)
                self.op("LDC")
            return
        self.expr(i)
        if stride > 1:
            self.binary_const("*", stride)
        base = d["base_pc"] + off
        if "ram" in d:
            self.op("LDX", d["ram"] + off)
            return
        if base < 4096:
            self.op("ADDI", base)
        else:
            self.op("LIT", base)
            self.op("ADD")
        self.op("LDC")

    def ex_un(self, e):
        if e.a == "!":
            inner = e.b
            if inner.k == "bin" and inner.a in NEGATED:
                return self.expr(Node("bin", e.pos, NEGATED[inner.a], inner.b, inner.c))
            self.expr(inner)
            self.op("LNOT")
        else:
            self.expr(e.b)
            self.op("NEG" if e.a == "-" else "INV")

    def ex_tern(self, e):
        v = self.const(e.a)
        if v is not None:
            return self.expr(e.b if v else e.c)
        no, end = self.label(), self.label()
        self.branch(e.a, no, False)
        self.expr(e.b)
        self.op("JMP", end)
        self.put(no)
        self.expr(e.c)
        self.put(end)

    def ex_bin(self, e):
        op, a, b = e.a, e.b, e.c
        if op in ("&&", "||"):
            no, end = self.label(), self.label()
            self.branch(e, no, False)
            self.op("LIT", 1)
            self.op("JMP", end)
            self.put(no)
            self.op("LIT", 0)
            self.put(end)
            return
        if op in ("+", "*", "&", "|", "^", "==", "!=") and self.const(a) is not None:
            a, b = b, a
        if op in ("<", "<=", ">", ">=") and self.const(a) is not None and self.const(b) is None:
            a, b, op = b, a, {"<": ">", "<=": ">=", ">": "<", ">=": "<="}[op]
        # (x + 3) + 5
        if op in ("+", "-") and self.const(b) is not None and a.k == "bin" and a.a in ("+", "-") and self.const(a.c) is not None and self.const(a) is None:
            k = (self.const(a.c) * (1 if a.a == "+" else -1) + self.const(b) * (1 if op == "+" else -1)) & M16
            self.expr(a.b)
            self.binary_const("+", k)
            return
        self.expr(a)
        self.binary_rhs(op, b)

    def binary_rhs(self, op, b):
        v = self.const(b)
        if v is not None:
            self.binary_const(op, v)
        else:
            self.expr(b)
            self.op(BINOP[op])

    def compare_const(self, op, v):
        s = s16(v)
        if op in ("==", "!="):
            if s == 0:
                self.op("LNOT")
            elif -2048 <= s < 2048:
                self.op("EQI", s)
            else:
                self.op("LIT", v)
                self.op("EQ")
            if op == "!=":
                self.op("LNOT")
            return
        if op in ("<=", ">") and s < 32767 and -2048 <= s + 1 < 2048:
            self.op("LTI", s + 1)
            if op == ">":
                self.op("LNOT")
        elif op in ("<", ">=") and -2048 <= s < 2048:
            self.op("LTI", s)
            if op == ">=":
                self.op("LNOT")
        else:
            self.op("LIT", v)
            self.op(BINOP[op])

    def binary_const(self, op, v):
        """TOS op constant."""
        s, pow2 = s16(v), v and not v & (v - 1)
        n = v.bit_length() - 1
        if op in NEGATED:
            return self.compare_const(op, v)
        if op in ("+", "-"):
            k = s if op == "+" else -s
            if k == 0:
                return
            if -4096 <= k < 4096:
                self.op("ADDI", k)
                return
        elif op == "&" and v == M16 or op in ("|", "^", "<<", ">>", ">>>") and v == 0 or op in ("*", "/") and v == 1:
            return
        elif op == "&" and v < 8192:
            self.op("ANDI", v)
            return
        elif op == "*" and pow2:
            self.op("SHLI", n)
            return
        elif op == "*" and v < 256:
            self.op("MULI", v)
            return
        elif op == "*" and v == M16:
            self.op("NEG")
            return
        elif op == "/" and pow2:
            self.op("SHRI", n)
            return
        elif op == "%" and pow2:
            return self.binary_const("&", v - 1) if v > 1 else self.binary_const("&", 0)
        elif op in ("<<", ">>", ">>>"):
            self.op({"<<": "SHLI", ">>": "SARI", ">>>": "SHRI"}[op], v & 15)
            return
        elif op == "^" and v == M16:
            self.op("INV")
            return
        self.op("LIT", v)
        self.op(BINOP[op])

    def branch(self, e, target, when):
        """Jumps to target if the truth of e equals `when`, falls through otherwise."""
        v = self.const(e)
        if v is not None:
            if bool(v) == when:
                self.op("JMP", target)
            return
        self.pos = e.pos
        if e.k == "un" and e.a == "!":
            return self.branch(e.b, target, not when)
        if e.k == "bin" and e.a in ("&&", "||"):
            if (e.a == "||") == when:
                self.branch(e.b, target, when)
                self.branch(e.c, target, when)
            else:
                skip = self.label()
                self.branch(e.b, skip, not when)
                self.branch(e.c, target, when)
                self.put(skip)
            return
        if e.k == "call" and self.comp.sym.get(e.a, {}).get("kind") == "inline":
            return self.branch(self.comp.expand(e), target, when)
        if e.k == "bin" and e.a in NEGATED and when:       # JZ jumps on false: test the opposite
            zero = e.a in ("==", "!=") and self.const(e.c) == 0
            if zero:
                self.expr(e.b)
                if e.a == "!=":
                    self.op("LNOT")
            else:
                self.expr(Node("bin", e.pos, NEGATED[e.a], e.b, e.c))
            self.op("JZ", target)
            return
        if e.k == "bin" and e.a == "!=" and self.const(e.c) == 0:
            self.expr(e.b)
        else:
            self.expr(e)
            if when:
                self.op("LNOT")
        self.op("JZ", target)

    # --------------------------------------------------------------------- calls
    def ex_call(self, e):
        if not self.call(e):
            fail(e.pos, f"'{e.a}' does not give a value")

    def args(self, e, n):
        if len(e.b) != n:
            fail(e.pos, f"'{e.a}' needs {n} argument{'s' if n != 1 else ''}, not {len(e.b)}")
        for x in e.b:
            self.expr(x)
        self.pos = e.pos

    def call(self, e):
        """Generates the call; true if a value is left on the stack."""
        name, c = e.a, self.comp
        self.pos = e.pos
        d = c.sym.get(name)
        if d:
            if d["kind"] == "inline":
                x = c.expand(e)
                if x.k == "call":
                    return self.call(x)
                self.expr(x)
                return True
            if d["kind"] != "func":
                fail(e.pos, f"'{name}' is not a function")
            self.args(e, len(d["params"]))
            self.op("CALL", name)
            return d["value"]
        if name in BUILTIN:
            n, op, value = BUILTIN[name]
            self.args(e, n)
            self.op(op)
            return bool(value)
        if name == "spawn":
            if len(e.b) not in (2, 3):
                fail(e.pos, "spawn(thread, function, argument)")
            t, f, a = e.b[0], e.b[1], e.b[2] if len(e.b) == 3 else Node("num", e.pos, 0)
            if f.k != "name" or c.sym.get(f.a, {}).get("kind") != "func":
                fail(f.pos, "spawn needs the name of a function")
            if len(c.sym[f.a]["params"]) > 1:
                fail(f.pos, "a thread function has at most one parameter")
            self.op("LIT", ("func", f.a))
            self.expr(Node("bin", e.pos, "|", Node("bin", e.pos, "<<", a, Node("num", e.pos, 5)), t))
            self.op("SPAWN")
            return False
        if name == "call":
            if len(e.b) not in (1, 2):
                fail(e.pos, "call(function address) or call(function address, argument)")
            t = tuple(sorted(c.reached(c.targets(e.b[0], len(e.b) - 1))))
            for f in t:
                if len(c.sym[f]["params"]) != len(e.b) - 1:
                    fail(e.pos, f"'{f}' can be called here and needs {len(c.sym[f]['params'])} arguments")
            if len(e.b) == 2:
                self.expr(e.b[1])
            self.expr(e.b[0])
            self.op("CALLI", t)
            return True
        if name in ("pairs", "save_id", "save_len"):
            self.args(e, 0)
            self.op("LIT", (name, ""))
            return True
        if name == "reboot":                                   # thread 0 starts again at address 0, a jump to the start-up code
            self.args(e, 0)
            self.op("LIT", 0)
            self.op("LIT", 0)
            self.op("SPAWN")
            return False
        if name == "cos8":
            self.args(e, 1)
            self.op("ADDI", 64)
            self.op("SIN8")
            return True
        if name in ("lo", "hi"):
            self.args(e, 1)
            self.op("ANDI", 255) if name == "lo" else self.op("SHRI", 8)
            return True
        if name == "peek":
            self.args(e, 1)
            self.op("LDX", 0)
            return True
        if name == "poke":
            if len(e.b) != 2:
                fail(e.pos, "poke(address, value)")
            self.expr(e.b[1])
            self.expr(e.b[0])
            self.op("STX", 0)
            return False
        if name == "addr":
            x = e.b[0]
            d = c.sym.get(x.a) if x.k in ("index", "field") else None
            if not d:
                fail(e.pos, "addr() needs a global")
            w = self.place_of(x, d)
            if w[0] == "fixed":
                self.op("LIT", w[1])
            elif w[1] is None:
                self.expr(w[2])
                self.op("SHLI", 4)
                self.binary_const("+", 0x1000 + w[3])
            else:
                self.binary_const("+", self.index(w))
            return True
        fail(e.pos, f"'{name}' is not defined")

    # ------------------------------------------------------------------ peephole
    JUMPS = ("JMP", "JZ", "JNZ")
    FLIP = {"JZ": "JNZ", "JNZ": "JZ"}

    def peephole(self):
        while self.pass_once():
            pass

    def pass_once(self):
        c, changed = self.code, False
        at = {i[1]: n for n, i in enumerate(c) if i[0] == "label"}

        def after(n):                                      # first instruction behind index n
            while n < len(c) and c[n][0] == "label":
                n += 1
            return n
        for i in c:                                        # jump to jump
            if i[0] in self.JUMPS:
                for _ in range(20):
                    n = after(at[i[1]])
                    if n < len(c) and c[n][0] == "JMP" and c[n][1] != i[1]:
                        i[1], changed = c[n][1], True
                    else:
                        break
        used = {i[1] for i in c if i[0] in self.JUMPS}
        out, dead = [], False
        for n, i in enumerate(c):
            if i[0] == "label":
                if i[1] in used:
                    dead = False
                    out.append(i)
                else:
                    changed = True
                continue
            if dead:
                changed = True
                continue
            if i[0] in self.JUMPS and after(at[i[1]]) == after(n + 1):       # jump to the next instruction
                changed = True
                if i[0] != "JMP":
                    out.append(["DROP", None, i[2]])
                continue
            if i[0] == "JMP":                                                # jump to a return
                t = after(at[i[1]])
                if t < len(c) and c[t][0] == "RET":
                    i, changed = ["RET", None, i[2]], True
            p = out[-1] if out else ["label"]
            if i[0] == "JMP" and p[0] in self.FLIP and after(at[p[1]]) == after(n + 1):       # a jump over a jump
                out[-1], changed = [self.FLIP[p[0]], i[1], p[2]], True
                continue
            if i[0] in self.FLIP and (p[0] == "LNOT" or p[0] == "EQI" and p[1] == 0):
                out[-1], changed = [self.FLIP[i[0]], i[1], i[2]], True
                continue
            if i[0] == "STL" and p[0] == "LIT" and isinstance(p[1], int) and -8 <= s16(p[1]) < 8:
                out[-1], changed = ["SETL", (i[1], s16(p[1])), i[2]], True
                continue
            if i[0] == "STG" and p[0] == "LIT" and p[1] in (0, 1) and i[1] < 1024:
                out[-1], changed = ["ONEG" if p[1] else "CLRG", i[1], i[2]], True
                continue
            if i[0] == "LDL" and p[0] == "STL" and p[1] == i[1]:
                out[-1], changed = ["TEE", p[1], p[2]], True
                continue
            if i[0] == "LNOT" and p[0] == "LNOT" and n + 1 < len(c) and c[n + 1][0] == "JZ":
                out.pop()
                changed = True
                continue
            if i[0] == "LNOT" and p[0] in ("EQ", "NE", "LTS", "LES", "GTS", "GES", "LTU", "GEU"):
                flip = {"EQ": "NE", "NE": "EQ", "LTS": "GES", "GES": "LTS", "LES": "GTS", "GTS": "LES", "LTU": "GEU", "GEU": "LTU"}
                out[-1], changed = [flip[p[0]], None, p[2]], True
                continue
            if i[0] == "DROP" and p[0] in ("LIT", "LDL", "LDG", "DUP"):
                out.pop()
                changed = True
                continue
            if i[0] == "DROP" and p[0] == "TEE":
                out[-1], changed = ["STL", p[1], p[2]], True
                continue
            if i[0] == "ADDI" and p[0] == "ADDI" and -4096 <= p[1] + i[1] < 4096:
                out[-1], changed = ["ADDI", p[1] + i[1], p[2]], True
                continue
            if i[0] in ("LDX", "STX") and p[0] == "ADDI" and 0 <= i[1] + p[1] < 0x2000:
                out[-1], changed = [i[0], i[1] + p[1], i[2]], True
                continue
            if i[0] == "ADD" and p[0] == "LIT" and isinstance(p[1], int) and -4096 <= s16(p[1]) < 4096:
                out[-1], changed = ["ADDI", s16(p[1]), i[2]], True
                continue
            out.append(i)
            if i[0] in ("JMP", "RET", "HALT"):
                dead = True
        # tail calls and returns merged into the instruction before
        res = []
        for i in out:
            p = res[-1] if res else ["label"]
            if i[0] == "RET" and p[0] == "CALL" and self.comp.sym[p[1]]["value"] == self.value:
                res[-1], changed = ["TAIL", p[1], p[2]], True
                continue
            res.append(i)
        self.code = res
        return changed

    # ------------------------------------------------------------- stacks, layout
    def callees(self):
        out = set()
        for i in self.code:
            if i[0] in ("CALL", "TAIL"):
                out.add(i[1])
            elif i[0] == "CALLI":
                out |= set(i[1])
        return out

    def effect(self, i):
        """(elements taken, elements left)"""
        op = i[0]
        if op in ("LIT", "LDG", "LDL"):
            return 0, 1
        if op in ("STG", "STL", "JZ", "JNZ"):
            return 1, 0
        if op in ("LDX", "ADDI", "ANDI", "EQI", "LTI", "TEE"):
            return 1, 1
        if op == "STX":
            return 2, 0
        if op in ("INCL", "SETL", "CLRG", "ONEG", "JMP", "RET", "label"):
            return 0, 0
        if op in ("CALL", "TAIL") and i[1] in self.comp.shared:
            return self.comp.funcs[i[1]].takes, self.comp.funcs[i[1]].leaves
        if op in ("CALL", "TAIL"):
            d = self.comp.sym[i[1]]
            return len(d["params"]), int(d["value"])
        if op == "CALLI":
            return 1 + (len(self.comp.sym[i[1][0]]["params"]) if i[1] else 0), 1
        _, pops, pushes, _, _ = isa.ALU[op]
        return pops, pushes

    def measure(self):
        """Stack need, counted from the first parameter; callees are already measured."""
        depth, at, need, rneed = self.takes, {}, self.takes, 1
        live = True
        for i in self.code:
            if i[0] == "label":
                if not live:
                    depth, live = at.setdefault(i[1], 0), True      # a loop head: statements start with an empty stack
                elif at.get(i[1], depth) != depth:
                    fail(i[2], "internal: stack depths differ")
                continue
            pops, pushes = self.effect(i)
            if depth < pops:
                fail(i[2], f"internal: stack underflow at {i[0]}")
            if i[0] in ("CALL", "TAIL", "CALLI"):
                for m in ([i[1]] if i[0] != "CALLI" else i[1]):
                    f = self.comp.funcs[m]
                    if depth - pops + f.need > need:
                        need, self.deep = depth - pops + f.need, m
                    rneed = max(rneed, f.rneed + (0 if i[0] == "TAIL" else 1))
            depth += pushes - pops
            if depth > need:
                need, self.deep = depth, None
            if i[0] in self.JUMPS:
                if at.setdefault(i[1], depth) != depth:
                    fail(i[2], "internal: stack depths differ at a jump")
            if i[0] in ("JMP", "RET", "HALT", "TAIL"):
                live = False
        self.need, self.rneed = need, rneed

    def place(self, pc):
        """Final instruction list with a return bit where possible; returns the next free address."""
        self.pc, self.final, self.labels = pc, [], {}
        fresh = True                                       # a label right before: do not merge
        for i in self.code:
            if i[0] == "label":
                self.labels[i[1]] = pc
                fresh = True
                continue
            if i[0] == "RET" and not fresh and self.final[-1][0] in isa.ALU and self.final[-1][0] != "CALLI":
                self.final[-1].append("ret")
                continue
            self.final.append(list(i))
            fresh = False
            pc += 1
        self.size = pc - self.pc
        return pc

    def emit(self, code, lines):
        for n, i in enumerate(self.final):
            op, arg = i[0], i[1]
            if isinstance(arg, tuple) and op == "LIT":
                arg = self.comp.resolve_ref(arg)
            if op == "LIT":
                w = isa.enc_lit(arg)
            elif op in ("LDG", "STG", "LDX", "STX", "ADDI", "ANDI"):
                w = isa.enc_mem(op, arg)
            elif op in ("EQI", "LTI"):
                w = (isa.enc_eqi if op == "EQI" else isa.enc_lti)(arg)
            elif op in ("LDL", "STL", "TEE"):
                w = isa.enc_tls(op, self.base + arg)
            elif op in ("INCL", "SETL"):
                w = isa.enc_tls(op, self.base + arg[0], arg[1])
            elif op in ("CLRG", "ONEG"):
                w = isa.enc_global(op, arg)
            elif op == "JMP":
                w = isa.enc_jmp(self.labels[arg])
            elif op in ("JZ", "JNZ"):
                w = (isa.enc_jz if op == "JZ" else isa.enc_jnz)(self.labels[arg])
            elif op == "CALL":
                w = isa.enc_call(self.comp.where[arg])
            elif op == "TAIL":
                w = isa.enc_jmp(self.comp.where[arg])
            elif op == "RET":
                w = isa.enc_alu("NOP", 0, True)
            else:
                w = isa.enc_alu(op, 0 if op == "CALLI" else arg or 0, "ret" in i[3:])
            code[self.pc + n] = w
            lines[self.pc + n] = i[2]


class Shared(Function):
    """A piece of code that several functions have in common."""

    def __init__(self, comp, name, code):
        self.comp, self.params, self.value, self.d = comp, [], False, dict(pos=code[0][2], name=name)
        self.code, self.strings, self.base, self.frame, self.pos, self.deep = code, [], 0, 0, code[0][2], None
        low = depth = 0
        for i in code:
            pops, pushes = self.effect(i)
            low = min(low, depth - pops)
            depth += pushes - pops
        self.takes, self.leaves = -low, depth - low
        if code[-1][0] == "CALL":
            code[-1][0] = "TAIL"
        elif code[-1][0] not in ("RET", "TAIL"):
            code.append(["RET", None, code[-1][2]])


class StartUp(Function):
    """Clears the variables, stores the initial values (block RAM keeps its contents after a reset), then main()."""

    def __init__(self, comp):
        self.comp, self.params, self.takes, self.value, self.d = comp, [], 0, False, dict(pos=("start-up", 0), name="__start")
        self.code, self.strings, self.frame, self.pos, self.deep = [], [], 1, ("start-up", 0), None
        n, k = comp.data_words, len(comp.init)
        L = lambda x: self.code.append(["label", x, self.pos])
        if n:
            self.op("LIT", n)
            self.op("STL", 0)
            L(1)
            self.op("INCL", (0, -1))
            self.op("LIT", 0)
            self.op("LDL", 0)
            self.op("STX", 0)
            self.op("LDL", 0)
            self.op("JNZ", 1)
        if k:
            self.op("LIT", ("init", ""))
            self.op("STL", 0)
            L(2)
            self.op("LDL", 0)
            self.op("ADDI", 1)
            self.op("LDC")
            self.op("LDL", 0)
            self.op("LDC")
            self.op("STX", 0)
            self.op("INCL", (0, 2))
            self.op("LDL", 0)
            self.op("LIT", comp.init_pc + 2 * k)
            self.op("EQ")
            self.op("JZ", 2)
        self.op("CALL", "main")
        if comp.sym["main"]["value"]:
            self.op("DROP")
        self.op("HALT")

    def callees(self):
        return {"main"}


def build(main, lang="zh", code_k=20, root=None, compact=True):
    root = root or os.path.join(ROOT, "game")
    c = Compiler(root, {"en": 0, "zh": 1}[lang], code_k * 1024, compact)
    c.sym_root = root
    return c.compile(main)


def main():
    ap = argparse.ArgumentParser(description="Pinch compiler")
    ap.add_argument("source")
    ap.add_argument("--lang", choices=["en", "zh"], default="zh")
    ap.add_argument("--code-k", type=int, default=20, help="code memory in units of 1024 words")
    ap.add_argument("--quick", action="store_true", help="do not look for repeated code (faster, larger program)")
    ap.add_argument("--mem", default=os.path.join(ROOT, "mem"))
    ap.add_argument("--build", default=os.path.join(ROOT, "build"))
    a = ap.parse_args()
    root = os.path.join(ROOT, "game")
    src = os.path.abspath(a.source)
    if not src.startswith(root + os.sep):
        root = os.path.dirname(src)
    try:
        c = build(os.path.relpath(src, root), a.lang, a.code_k, root, not a.quick)
    except PinchError as e:
        sys.exit(f"error: {e}")
    c.write(a.mem, a.build)
    print(c.report())
    big = sorted(((f.size, n) for n, f in c.funcs.items()), reverse=True)[:8]
    print("largest functions: " + ", ".join(f"{n} {s}" for s, n in big))


if __name__ == "__main__":
    main()
