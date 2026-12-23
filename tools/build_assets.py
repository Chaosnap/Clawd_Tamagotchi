#!/usr/bin/env python3
"""Turns the drawings in assets/ into memory images and names for scripts. Format: docs/spec/ASSETS.md.

   python3 tools/build_assets.py            writes mem/, game/gen/assets.pin and previews in build/art/
   python3 tools/build_assets.py --quiet    no previews
   python3 tools/build_assets.py --look garden forest    only previews of these scenes, nothing is written to mem/;
                                            --spots shows where people stand"""
import glob
import importlib
import json
import os
import random
import sys

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "assets"), os.path.join(ROOT, "tb", "ref")]
import palette as P                                                      # noqa: E402
from pixart import Canvas, check_life_form, sheet, write_png             # noqa: E402

GFX_ROWS, MAX_TILES, WORLD_WORDS, NMAPS = 14336, 1024, 12288, 16
FRONT, SOLID, PLATFORM = 3, 1, 2
MERGE = {1: 3, 2: 2}         # a tile that occurs once (twice) in a map may differ from another in so many pixels and still become the same


class ArtError(Exception):
    pass


LOOK = [a for a in sys.argv[1:] if not a.startswith("-")] if "--look" in sys.argv else []


def load(kind):
    names = sorted(os.path.basename(f)[:-3] for f in glob.glob(os.path.join(ROOT, "assets", kind, "*.py")) if not f.endswith("__init__.py"))
    if LOOK and kind == "scenes":
        names = [n for n in names if n in LOOK + ["common", "outdoor"]]
    return {n: importlib.import_module(f"{kind}.{n}") for n in names}


def pack(sets, bins, what, private=(), start=(), full=None, tries=40):
    """Distributes colour sets over `bins` sub-palettes of 15 colours. Returns the palettes (lists) and a dict set -> number.
    A private palette starts with colours that only its owner uses (scripts change them); the rest of it is open to all.
    start: palettes that exist already; they keep their order and may grow. full: how many colours each of them may have in the end.
    tries: how often the search starts anew before it gives up."""
    todo = {frozenset(s) for s in sets if s}
    big = max((len(s) for s in todo), default=0)
    if big > 15:
        raise ArtError(f"{what}: a tile or sprite has {big} colours")
    mask = lambda s: sum(1 << c for c in s)
    top = sorted((mask(s) for s in todo if not any(s < o for o in todo)), key=lambda m: (-m.bit_count(), m))
    room = full or [15 - len(private[i][0]) if i < len(private) else 15 for i in range(bins)]
    base = [mask(set(rest) - set(fixed)) for fixed, rest in private] + [mask(s) for s in start]
    base += [0] * (bins - len(base))
    cache_file = os.path.join(ROOT, "build", f"pack_{what}.json")
    key = [top, room, base]
    old = {}
    try:
        with open(cache_file) as f:
            cached = json.load(f)
        place = cached["place"] if cached["key"] == key else None
        old = {m: b for m, b in zip(cached["key"][0], cached["place"]) if b < bins}
    except (OSError, ValueError, KeyError):
        place = None
    if place is None:                                         # simulated annealing: cost = colours that do not fit
        best = None
        for seed in range(-2 if old else 0, tries):              # the last solution is a good start when only a few drawings have changed
            rnd = random.Random(seed)
            members, where = [[] for _ in range(bins)], []
            for m in top:
                b = old[m] if seed < 0 and m in old else min(range(bins), key=lambda b: (max(0, (union(members[b]) | base[b] | m).bit_count() - room[b]), (union(members[b]) | base[b] | m).bit_count() - (union(members[b]) | base[b]).bit_count(), rnd.random()))
                members[b].append(m)
                where.append(b)
            cost = lambda b, ms: max(0, (union(ms) | base[b]).bit_count() - room[b])
            now = [cost(b, members[b]) for b in range(bins)]
            total, heat = sum(now), .4 if seed >= 0 else .15
            for step in range(200000):
                if not total:
                    break
                heat *= .999993                           # down to .1
                k, b = rnd.randrange(len(top)), rnd.randrange(bins)
                a, m = where[k], top[k]
                if a == b:
                    continue
                rest = members[a][:]
                rest.remove(m)
                ca, cb = cost(a, rest), cost(b, members[b] + [m])
                d = ca + cb - now[a] - now[b]
                if d <= 0 or rnd.random() < 2.718 ** (-d / heat):
                    members[a], where[k] = rest, b
                    members[b].append(m)
                    now[a], now[b], total = ca, cb, total + d
            if best is None or total < best[0]:
                best = (total, where)
            if not total:
                break
        if best[0]:
            raise ArtError(f"{what}: {best[0]} colours too many for {bins} sub-palettes")
        place = best[1]
        os.makedirs(os.path.dirname(cache_file), exist_ok=True)
        with open(cache_file, "w") as f:
            json.dump({"key": key, "place": place}, f)
    used = base[:]
    for m, b in zip(top, place):
        used[b] |= m
    head = [list(f) for f, _ in private] + [list(s) for s in start]
    head += [[] for _ in range(bins - len(head))]
    known = [set(h) if i >= len(private) else set() for i, h in enumerate(head)]
    pals = [head[i] + [c for c in range(64) if used[i] >> c & 1 and c not in known[i]] for i in range(bins)]
    while pals and not pals[-1]:
        pals.pop()
    return pals, {s: next(i for i in range(bins) if mask(s) & ~used[i] == 0) for s in todo}


def union(masks):
    u = 0
    for m in masks:
        u |= m
    return u


def words(canvas, value):
    """32-bit graphics rows, leftmost pixel in the top nibble"""
    out = []
    for y in range(canvas.h):
        for x in range(0, canvas.w, 8):
            v = 0
            for c in canvas.px[y][x:x + 8]:
                v = v << 4 | (0 if c is None else value[c])
            out.append(v)
    return out


class Build:
    def __init__(self):
        self.notes = []
        self.scenes = load("scenes")
        self.sprites = load("sprites")
        self.sets, self.maps = [], []
        for n, m in self.scenes.items():
            self.sets += getattr(m, "TILES", [])
            self.maps += [m.SCENE] if hasattr(m, "SCENE") else getattr(m, "SCENES", [])
        self.maps.sort(key=lambda s: s.map_id)
        self.scenes_of = {s.name: n for n, m in self.scenes.items() for s in ([m.SCENE] if hasattr(m, "SCENE") else getattr(m, "SCENES", []))}
        self.set_names = {s.name: s for s in self.sets}
        self.anims = [a for m in self.sprites.values() for a in getattr(m, "ANIMS", [])]
        names = [a.name for a in self.anims]
        if len(set(names)) != len(names) or len(self.set_names) != len(self.sets) or len({s.map_id for s in self.maps}) != len(self.maps):
            raise ArtError("a name or map id is used twice")
        self.gfx = [0] * 8
        self.tiles()
        self.sprite_rows()
        self.world()
        if len(self.gfx) > GFX_ROWS:
            raise ArtError(f"{len(self.gfx)} graphics rows, {GFX_ROWS} available")

    # ------------------------------------------------------------------ tiles
    def cells(self, s):
        """(tx, ty, picture or None, attribute) of a scene"""
        for ty in range(s.th):
            for tx in range(s.tw):
                b, f = s.back.crop(tx * 8, ty * 8, 8, 8), s.front.crop(tx * 8, ty * 8, 8, 8)
                attr = SOLID if (tx, ty) in s.solid else PLATFORM if (tx, ty) in s.platform else 0
                if f.colours():
                    attr = attr or FRONT
                    b = b.paste(f, 0, 0)
                yield tx, ty, b if b.colours() else None, attr

    def tiles(self):
        """Tile sets first: consecutive numbers, never merged, the same sub-palettes everywhere. Every map then gets 16 sub-palettes
        of its own that begin with those of the sets; the script loads them when the map is entered."""
        key = lambda c: tuple(tuple(r) for r in c.px)
        sets = [frozenset(s.canvas.colours()) for s in self.sets]
        for bins in range((len(frozenset().union(*sets)) + 14) // 15, 17):
            try:
                self.setpals, where = pack(sets, bins, "sets", tries=3)
                break
            except ArtError:
                continue
        self.tset, self.count, known = {}, {}, {}
        for s in self.sets:
            pal = where[frozenset(s.canvas.colours())]
            value = {c: i + 1 for i, c in enumerate(self.setpals[pal])}
            first, n = len(self.gfx) // 8, s.canvas.w * s.canvas.h // 64
            self.tset[s.name] = (pal << 10 | first, s.canvas.w // 8, s.canvas.h // 8)
            for i in range(n):
                pic = s.canvas.crop(i % (s.canvas.w // 8) * 8, i // (s.canvas.w // 8) * 8, 8, 8)
                self.gfx += words(pic, value)
                if pic.colours():                             # scenes that paint the same picture use the tile of the set
                    known.setdefault(key(pic), self.tset[s.name][0] + i)
        self.count["tile sets"] = len(self.gfx) // 8 - 1
        same, shapes = {}, {}                                 # graphics words -> tile number; shape without colours -> graphics words
        self.cellmaps, self.mappals = {}, {}
        for m in self.maps:
            grid, loose, often = [[(None, 0)] * m.tw for _ in range(m.th)], {}, {}
            for tx, ty, pic, attr in self.cells(m):
                k = key(pic) if pic else None
                if k and k not in known:
                    loose.setdefault(k, pic)
                    often[k] = often.get(k, 0) + (9 if (tx, ty) in getattr(m, "keep", ()) else 1)
                grid[ty][tx] = (k, attr)
            big = [k for k, pic in loose.items() if len(pic.colours()) > 15]
            if big:
                raise ArtError(f"{m.name}: a tile has more than 15 colours at {[(x, y) for y in range(m.th) for x in range(m.tw) if grid[y][x][0] in big]}")
            alias = self.merge(loose, often)
            pals, where, words_of = self.assign(m.name, {k: loose[k] for k in loose if k not in alias}, shapes)
            word, before = dict(known), len(same)
            for k, w in words_of.items():
                if w not in same:
                    same[w] = len(self.gfx) // 8
                    self.gfx += w
                word[k] = where[k] << 10 | same[w]
            word.update({k: word[v] for k, v in alias.items()})
            self.count[m.name] = len(same) - before
            self.mappals[m.name] = pals
            self.cellmaps[m.name] = [[a << 14 | (word[k] if k else 0) for k, a in row] for row in grid]
        self.ntiles = len(self.gfx) // 8
        if self.ntiles > MAX_TILES:
            raise ArtError(f"{self.ntiles} tiles, 1023 available: {self.count}")

    @staticmethod
    def merge(loose, often):
        """Rare tiles that differ from a more frequent one in few pixels are replaced by it. `Scene.keep` protects cells whose detail matters."""
        alias, keep = {}, []
        for k in sorted(loose, key=lambda k: -often[k]):
            flat, limit = [c for r in k for c in r], MERGE.get(often[k], 0)
            for other, o in keep:
                n = 0
                for a, b in zip(flat, o):
                    if a != b:
                        n += 1 if a is not None and b is not None else 99
                        if n > limit:
                            break
                if n <= limit:
                    alias[k] = other
                    break
            else:
                keep.append((k, flat))
        return alias

    def assign(self, name, loose, shapes):
        """Sub-palettes of a map. A tile that has the shape of an older tile (of any map) in other colours gets the same graphics:
        its colours are put on the same places of a sub-palette. Returns palettes, number per tile, graphics words per tile."""
        def shape(k):
            seen = {}
            return tuple(-1 if c is None else seen.setdefault(c, len(seen)) for r in k for c in r)
        shared = [k for k in loose if shape(k) in shapes]
        while True:
            slots = [[None] + p + [None] * (15 - len(p)) for p in self.setpals + [[]] * (16 - len(self.setpals))]
            where, out = {}, {}
            for k in sorted(shared, key=lambda k: -len(loose[k].colours())):
                w = shapes[shape(k)]
                need = {}
                for y in range(8):
                    for x in range(8):
                        v = w[y] >> 28 - 4 * x & 15
                        if v:
                            need[v] = k[y][x]
                fit = [(sum(s[v] is None for v in need), -sum(v is not None for v in s), i) for i, s in enumerate(slots) if all(s[v] in (None, c) for v, c in need.items())]
                if fit:
                    i = min(fit)[2]
                    for v, c in need.items():
                        slots[i][v] = c
                    where[k], out[k] = i, w
            rest = {k: p for k, p in loose.items() if k not in out}
            have = [[c for c in dict.fromkeys(s[1:]) if c is not None] for s in slots]
            try:
                _, place = pack([frozenset(p.colours()) for p in rest.values()], 16, name, start=have, full=[len(h) + s.count(None) - 1 for h, s in zip(have, slots)])
                break
            except ArtError:
                if not shared:
                    raise
                shared = shared[:len(shared) * 3 // 4]
        for k, p in rest.items():
            i = where[k] = place[frozenset(p.colours())]
            for c in sorted(p.colours()):
                if c not in slots[i]:
                    slots[i][slots[i].index(None, 1)] = c
            out[k] = tuple(words(p, {c: slots[i].index(c) for c in p.colours()}))
            shapes.setdefault(shape(k), out[k])
        return [[c or 0 for c in s[1:]] for s in slots], where, out

    # ---------------------------------------------------------------- sprites
    def sprite_rows(self):
        own, sets = {}, []
        for a in self.anims:
            colours = [frozenset(f.colours()) for f in a.frames]
            if a.fixed:
                own.setdefault(a.fixed, set()).update(set(a.fixed).union(*colours))
            else:
                sets += colours if a.strip else [frozenset().union(*colours)]
        private = sorted(own.items())
        self.spals, where = pack(sets, 16, "sprites", private)
        self.anim, self.strip = {}, {}
        for a in self.anims:
            whole = frozenset().union(*(f.colours() for f in a.frames))
            first, pals = len(self.gfx), []
            for f in a.frames:
                pal = [k for k, _ in private].index(a.fixed) if a.fixed else where[frozenset(f.colours()) if a.strip else whole]
                value = {}
                for i, c in enumerate(self.spals[pal]):       # the owner of a private palette takes the first entry of a colour, others the last
                    if a.fixed and c in value or not a.fixed and pal < len(private) and i < len(private[pal][0]):
                        continue
                    value[c] = i + 1
                self.gfx += words(f, value)
                pals.append(pal + 16)
            self.anim[a.name] = (first, pals[0])
            if a.strip:
                self.strip[a.name] = pals

    # ------------------------------------------------------------------ world
    def world(self):
        self.mem, self.base = [], {}
        for m in self.maps:
            self.base[m.name] = len(self.mem)
            for row in self.cellmaps[m.name]:
                self.mem += row
        self.look, kept = {}, {}                              # what a map loads when it is entered; equal blocks are kept once
        for m in self.maps:
            block = []
            for p in self.mappals[m.name]:                    # sub-palettes: 128 words, two colours per word
                p = [0] + p + [0] * (15 - len(p))
                block += [p[k + 1] << 8 | p[k] for k in range(0, 16, 2)]
            at = []
            for b in (tuple(block), tuple(near << 8 | far for near, far in getattr(m, "hills", None) or self.hills())):
                if b not in kept:
                    kept[b] = len(self.mem)
                    self.mem += b
                at.append(kept[b])
            self.look[m.name] = at
        if len(self.mem) > WORLD_WORDS:
            raise ArtError(f"{len(self.mem)} map cells, {WORLD_WORDS} available")

    def bg(self, m):
        def val(v):
            return self.tset[v][0] if isinstance(v, str) else v
        return m.bg.get("mode", 0), val(m.bg.get("a", 0)), val(m.bg.get("b", 0)), val(m.bg.get("c", 0))

    def subpal(self, name="TITLE"):
        tiles = self.mappals.get(name, self.setpals + [[]] * (16 - len(self.setpals)))
        rows = [[0] + p + [0] * (15 - len(p)) for p in tiles]
        rows += [[0] + p + [0] * (15 - len(p)) for p in self.spals] + [[0] * 16] * (16 - len(self.spals))
        return [c for r in rows for c in r]

    @staticmethod
    def hills():
        import math
        s = lambda p: round(127 * math.sin(p * math.pi / 128))
        return [(18 + (s(3 * i) * 8 + s(7 * i + 40) * 4 >> 7), 30 + (s(2 * i + 80) * 9 + s(5 * i) * 5 >> 7)) for i in range(256)]

    def skyline(self, m=None):
        return [near << 8 | far for near, far in getattr(m, "hills", None) or self.hills()]

    # ------------------------------------------------------------------ files
    def write(self):
        mem = os.path.join(ROOT, "mem")
        os.makedirs(mem, exist_ok=True)

        def put(name, values, width, total=None):
            values = list(values) + [0] * ((total or len(values)) - len(values))
            with open(os.path.join(mem, name), "w") as f:
                f.write("\n".join(f"{v:0{width}x}" for v in values) + "\n")
        gfx = self.gfx + [0] * (GFX_ROWS - len(self.gfx))
        for i in range(0, GFX_ROWS, 4096):                   # 36 bits per word: the first digit belongs to tools/pinch.py, leave it as it is
            name = f"gfx_b{i // 4096}.mem"
            old = open(os.path.join(mem, name)).read().split() if os.path.exists(os.path.join(mem, name)) else []
            put(name, [(int(o[:-8] or "0", 16) if o else 0) << 32 | v for o, v in zip(old + [""] * GFX_ROWS, gfx[i:i + 4096])], 9)
        world = self.mem + [0] * (WORLD_WORDS - len(self.mem))
        for i in range(0, WORLD_WORDS, 4096):
            put(f"world_b{i // 4096}.mem", world[i:i + 4096], 4)
        put("pal_rg.mem", [r << 8 | g for r, g, b in P.RGB], 4)
        put("pal_b.mem", [b for r, g, b in P.RGB], 2)
        put("vidtab.mem", self.subpal() + self.skyline(), 4, 1024)
        forms = getattr(self.sprites.get("creatures"), "FORMS", [])
        life = []
        for pair in forms:
            for c in pair:
                check_life_form(c)
                v = 0
                for y in range(4):
                    for x in range(8):
                        v = v << 2 | (c.px[y][x] or 0)
                life.append(v)
        put("life_forms.mem", life, 16, 32)
        self.names()

    def names(self):
        o = ["// Generated by tools/build_assets.py - do not edit.", "", f"const LIT = {0xC0};              // palette index of a colour at full light"]
        o += [f"const C_{n} = {i};" for i, n in enumerate(P.NAMES)] + [""]
        table, rig = [], []
        for i, a in enumerate(self.anims):
            gfx, pal = self.anim[a.name]
            o.append(f"const A_{a.name} = {i};")
            n = 1 if a.strip else len(a.frames)
            aux = (a.at[0] & 63) << 5 | a.at[1]
            if a.rigs:
                aux = len(rig)
                for r in a.rigs:
                    (fx, fh), (hx, hh) = r["face"], r["head"]
                    rig.append(hh << 9 | (fx & 15) << 5 | fh)
            table += [gfx, (n - 1) << 11 | (a.w // 8) << 8 | a.h, pal << 8 | 0x80 | a.mode << 5 | (a.tpf - 1), a.split << 11 | aux]
        o += ["table ANIM = {             // gfx, shape, {sub-palette, restart, mode, ticks-1}, {split, dx[5:0], n[4:0]} or for bodies {split, rig number}"]
        o += ["  " + ", ".join(f"0x{v:04X}" for v in table[i:i + 12]) + "," for i in range(0, len(table), 12)] + ["};", ""]
        o += ["table RIG = {              // {head height, face dx[3:0], face height} per frame of a body"]
        o += ["  " + ", ".join(f"0x{v:04X}" for v in rig[i:i + 12]) + "," for i in range(0, len(rig), 12)] + ["};", ""]
        for n, pals in self.strip.items():
            a = next(a for a in self.anims if a.name == n)
            o.append(f"const G_{n} = {self.anim[n][0]}, R_{n} = {a.h * a.w // 8};")
            o.append(f"table PAL_{n} = {{ " + ", ".join(map(str, pals)) + " };")
        for m in self.sprites.values():
            c = getattr(m, "CONSTS", {})
            o += ["const " + ", ".join(f"{k} = {v}" for k, v in list(c.items())[i:i + 8]) + ";" for i in range(0, len(c), 8)]
            for k, v in getattr(m, "TABLES", {}).items():
                o.append(f"table {k} = {{ " + ", ".join(f"0x{x:X}" for x in v) + " };")
        o.append("")
        for n, (w, tw, th) in self.tset.items():
            o.append(f"const T_{n} = 0x{w:04X}, T_{n}_W = {tw}, T_{n}_H = {th};")
        o.append("")
        maps = {m.map_id: m for m in self.maps}
        rows = []
        for i in range(NMAPS):
            m = maps.get(i)
            if not m:
                rows += [0] * 8
                continue
            o.append(f"const M_{m.name} = {i}, M_{m.name}_BASE = {self.base[m.name]}, M_{m.name}_W = {m.tw}, M_{m.name}_H = {m.th};")
            for s, (x, y) in m.spots.items():
                o.append(f"const S_{m.name}_{s}_X = {x}, S_{m.name}_{s}_Y = {y};")
            rows += [self.base[m.name], m.wrap << 15 | m.th << 8 | m.tw, *self.bg(m), *self.look[m.name]]
        o += ["table MAPS = {             // tile RAM address, {wrap, height, width}, backdrop mode, BGA, BGB, BGC; tile RAM addresses of the sub-palettes (128 words, two colours each) and of the hills (256 words)"]
        o += ["  " + ", ".join(f"0x{v & 0xFFFF:04X}" for v in rows[i:i + 8]) + "," for i in range(0, len(rows), 8)] + ["};", ""]
        with open(os.path.join(ROOT, "game", "gen", "assets.pin"), "w") as f:
            f.write("\n".join(o))

    # --------------------------------------------------------------- pictures
    def frame(self, m):
        """a compose.Frame that shows this map"""
        from compose import Frame
        f = Frame(self.gfx + [0] * (GFX_ROWS - len(self.gfx)), self.subpal(m.name), self.skyline(m), self.mem[self.base[m.name]:self.base[m.name] + m.tw * m.th], (m.tw, m.th, m.wrap))
        f.map = m.map_id
        f.mode, *bg = self.bg(m)
        f.bg = tuple(bg)
        f.ents = [[0] * 16 for _ in range(64)]
        return f

    def entity(self, name, x, y, m, layer=1, flags=0, frame=0, pose=0, shadow=False):
        a = next(a for a in self.anims if a.name == name)
        gfx, pal = self.anim[name]
        return [x << 5 & 0xFFFF, y << 5 & 0xFFFF, 0, 0, 1 | flags, m | pal << 4 | layer << 9 | shadow << 11, gfx, (len(a.frames) - 1) << 11 | (a.w // 8) << 8 | a.h,
                3 << 5 | frame << 8, 0, 0, 1 if shadow else 0, 0, 0, 0, pose]

    def previews(self, only=()):
        art = os.path.join(ROOT, "build", "art")
        os.makedirs(art, exist_ok=True)
        for m in self.maps:
            if only and m.name.lower() not in only and not (LOOK and self.scenes_of.get(m.name) in only):
                continue
            rgb = list(P.RGB)
            for k, v in getattr(m, "look", {}).items():
                rgb[k] = v
            level = [[tuple(int(v * k) for v in c) for c in rgb] for k in (.32, .52, .76, 1)]
            shots = []
            for cy in sorted({min(y, max(0, m.th * 8 - 96)) for y in range(0, m.th * 8, 96)}):
                line = [[] for _ in range(96)]
                for cx in range(0, m.tw * 8, 160):
                    cx = min(cx, m.tw * 8 - 160)
                    f = self.frame(m)
                    f.cam = (cx, cy)
                    shot = [[level[lv][c] for lv, c in row] for row in f.render()]
                    for x, y in m.spots.values() if "--spots" in sys.argv else []:
                        for py in range(16):
                            for px in range(24):
                                X, Y, k = x - 12 + px - cx, y - 16 + py - cy, self.sprites["clawd"]._ref.get(px, py)
                                if k is not None and 0 <= X < 160 and 0 <= Y < 96:
                                    shot[Y][X] = P.RGB[k]
                    for y, row in enumerate(shot):
                        line[y] += row + [(255, 0, 255)] * (cx + 160 < m.tw * 8)
                shots += line
            write_png(os.path.join(art, f"map_{m.name.lower()}.png"), shots, 4)
        for n, m in self.sprites.items():
            if getattr(m, "ANIMS", None) and (not only or n in only):
                sheet(m.ANIMS, os.path.join(art, n + ".png"), 4, 210)

    def listing(self):
        """docs/spec/ART_LIST.md"""
        mode = {0: "LOOP", 1: "ONCE", 2: "PINGPONG", 3: "HOLD"}
        o = ["# Art list", "", "Generated by `tools/build_assets.py`. Names as in `game/gen/assets.pin`; format and drawing rules: [`ASSETS.md`](ASSETS.md). Sizes in pixels, *rows* = rows of graphics memory (32 bits)."]
        for n, m in self.sprites.items():
            if getattr(m, "ANIMS", None):
                o += ["", f"## {n}: {(m.__doc__ or '').strip().splitlines()[0]}", "", "| Animation | Size | Frames | Ticks per frame | Rows |", "|---|---|---|---|---|"]
                o += [f"| {a.name} | {a.w}x{a.h} | {len(a.frames)}{' pictures' if a.strip else ''} | {'-' if a.strip or a.mode == 3 else f'{a.tpf} {mode[a.mode]}'} | {a.rows} |" for a in m.ANIMS]
        o += ["", "## Scenes", "", "| Map | Tiles | New graphics | Spots |", "|---|---|---|---|"]
        o += [f"| {m.map_id} {m.name} | {m.tw} x {m.th} | {self.count[m.name]} | {', '.join(m.spots)} |" for m in self.maps]
        o += ["", "## Tile sets", "", ", ".join(f"{s.name} {s.canvas.w // 8}x{s.canvas.h // 8}" for s in self.sets), ""]
        with open(os.path.join(ROOT, "docs", "spec", "ART_LIST.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(o))

    def report(self):
        s = {n: sum(a.rows for a in getattr(m, "ANIMS", [])) for n, m in self.sprites.items()}
        print(f"tiles {self.ntiles - 1}/1023  sprite rows {sum(s.values())}  graphics {len(self.gfx)}/{GFX_ROWS}  sub-palettes: sets {len(self.setpals)}, maps {max([sum(any(p) for p in v) for v in self.mappals.values()] or [0])}/16, sprites {len(self.spals)}/16  world {len(self.mem)}/{WORLD_WORDS}")
        print("  tiles:", ", ".join(f"{k} {v}" for k, v in self.count.items()))
        print("  sprites:", ", ".join(f"{k} {v}" for k, v in s.items()))


if __name__ == "__main__":
    try:
        b = Build()
    except ArtError as e:
        sys.exit(f"assets: {e}")
    if not LOOK:
        b.write()
        b.listing()
    b.report()
    if "--quiet" not in sys.argv:
        b.previews([a for a in sys.argv[1:] if not a.startswith("-")])
