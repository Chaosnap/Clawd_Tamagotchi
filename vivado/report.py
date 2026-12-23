#!/usr/bin/env python3
"""Turns the Vivado reports of builds into the tables of docs/PERFORMANCE.zh.md.
   python3 vivado/report.py modules TAG           resources per module
   python3 vivado/report.py builds TAG [TAG ...]  one line per build: settings, resources, timing, power
   python3 vivado/report.py publish TAG FOLDER    copies the reports without names of machines and folders"""
import os
import re
import sys

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
NAMES = [                                                     # instances of a row, name
    (["u_cpu"], "claw_core（32 线程处理器，含程序、数据）"), (["u_ent"], "entity_engine"), (["u_part"], "particle_engine"),
    (["u_life"], "life_engine"), (["u_ca"], "ca_engine"), (["u_path"], "path_engine"), (["u_comp"], "compositor（含全部美术）"),
    (["u_pal"], "palette_engine"), (["u_term"], "term_engine"), (["u_tin", "u_inp"], "term_input + input_ctrl"), (["u_led"], "led_engine"),
    (["u_flash", "u_uart"], "flash_ctrl + uart_phy"), (["u_world"], "world_mem"),
]


def text(tag, name):
    return open(os.path.join(OUT, tag, name), encoding="utf-8", errors="replace").read()


def cells(tag):
    """instance -> LUTs, logic, LUT RAM, shift registers, FFs, RAMB36, RAMB18, DSPs"""
    out = {}
    for line in text(tag, "rpt_hierarchy.txt").splitlines():
        w = [x.strip() for x in line.split("|")[1:-1]]
        if len(w) == 10 and w[2].isdigit() and w[0] not in out:
            out[w[0]] = [int(x) for x in w[2:]]
    return out


def number(s, pattern):
    m = re.search(pattern, s)
    return float(m[1]) if m else float("nan")


def ram(v):
    return f"{v[5] + v[6] / 2:g}"


def modules(tag):
    c = cells(tag)
    total = c["clawd_top"]
    print("| 模块 | LUT | 其中分布式 RAM | FF | DSP | RAMB36 |\n|---|---|---|---|---|---|")
    rest = list(total)
    for keys, name in NAMES:
        v = [sum(x) for x in zip(*(c[k] for k in keys if k in c))]
        rest = [a - b for a, b in zip(rest, v)]
        print(f"| {name} | {v[0]:,} | {v[2]:,} | {v[4]:,} | {v[7]} | {ram(v)} |")
    print(f"| 其余（sys_ctrl、随机数、实体表、总线、复位） | {rest[0]:,} | {rest[2]:,} | {rest[4]:,} | {rest[7]} | {ram(rest)} |")
    print(f"| **合计** | **{total[0]:,}（{total[0] / 208:.1f}%）** | **{total[2]:,}** | **{total[4]:,}（{total[4] / 416:.1f}%）** | **{total[7]}（{total[7] / .9:.0f}%）** | **{ram(total)}（{(total[5] + total[6] / 2) * 2:.0f}%）** |")


def builds(tags):
    print("| 时钟 | 粒子 | 生物 | LUT | FF | DSP | RAMB36 | 建立时间余量 | 估计上限 | 功耗 |\n|---|---|---|---|---|---|---|---|---|---|")
    for tag in tags:
        s, v = text(tag, "summary.txt"), cells(tag)["clawd_top"]
        opt = dict(re.findall(r"^(clk|n_part|n_life) +(\d+)", s, re.M))
        wns, fmax, watt = number(s, r"WNS +(-?[\d.]+)"), number(s, r"Fmax +([\d.]+)"), number(text(tag, "rpt_power.txt"), r"Total On-Chip Power \(W\) *\| *([\d.]+)")
        print(f"| {opt['clk']} MHz | {opt['n_part']} | {opt['n_life']} | {v[0]:,} | {v[4]:,} | {v[7]} | {ram(v)} | {wns:+.2f} ns | {fmax:.0f} MHz | {watt:.2f} W |")


def publish(tag, to):
    """copies the reports that are worth reading, without names of machines and folders"""
    os.makedirs(to, exist_ok=True)
    for name in ("summary", "rpt_utilization", "rpt_hierarchy", "rpt_timing", "rpt_clocks", "rpt_power", "rpt_drc", "rpt_methodology", "rpt_cdc"):
        s = text(tag, name + ".txt")
        s = re.sub(r"^\| (Host|Command) *:.*\n", "", s, flags=re.M)
        if name == "rpt_timing":                              # the summary and the worst paths; the rest is hundreds of pages
            s = s[:s.find("\n", 60000)] + "\n\n(shortened; the whole report is made by vivado/build.tcl)\n" if len(s) > 60000 else s
        assert not re.search(r"/(home|media|Users|root|tmp|mnt)/|@[a-z]+[.-]", s), name
        with open(os.path.join(to, name.replace("rpt_", "") + ".txt"), "w", encoding="utf-8") as f:
            f.write(s)


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("modules", "builds", "publish"):
        sys.exit(__doc__)
    {"modules": lambda: modules(sys.argv[2]), "builds": lambda: builds(sys.argv[2:]), "publish": lambda: publish(*sys.argv[2:4])}[sys.argv[1]]()
