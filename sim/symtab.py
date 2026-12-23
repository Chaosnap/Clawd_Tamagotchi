#!/usr/bin/env python3
"""build/sym.txt for the simulator: addresses of script variables and registers, function starts, constants."""
import json
import os
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import pinch                                                                  # noqa: E402,F401

g = json.load(open("build/game.sym.json", encoding="utf-8"))
out = []
for n, d in g["vars"].items():
    f = d.get("fields") or {}
    f = {x: i for i, x in enumerate(f)} if isinstance(f, list) else f
    out.append(f"v {n} {d['addr']} {d['words']} {max(1, len(f))} " + " ".join(f"{k}:{v}" for k, v in f.items()))
src = open("game/gen/regs.pin", encoding="utf-8").read()
import re                                                                     # noqa: E402
for m in re.finditer(r"^io (\w+) @ (0x\w+);", src, re.M):
    out.append(f"v {m[1]} {int(m[2], 16)} 1 1")
for m in re.finditer(r"^mem (\w+) @ (0x\w+) \[(\d+)\];", src, re.M):
    out.append(f"v {m[1]} {int(m[2], 16)} {m[3]} 1")
for m in re.finditer(r"^record (\w+) @ (0x\w+) \[(\d+)\] stride (\d+) \{([^}]*)\}", src, re.M):
    out.append(f"v {m[1]} {int(m[2], 16)} {int(m[3]) * int(m[4])} {m[4]} " + " ".join(f"{x.strip()}:{i}" for i, x in enumerate(m[5].split(","))))
out += [f"c {n} {v}" for n, v in g["consts"].items()]
out += [f"f {n} {v[0]}" for n, v in g["funcs"].items()]
open("build/sym.txt", "w").write("\n".join(out) + "\n")
