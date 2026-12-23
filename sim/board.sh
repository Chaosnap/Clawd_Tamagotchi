#!/usr/bin/env bash
# Plays a scenario on the whole board from the outside: 2 Mbaud serial line, flash, lamps, all 2.7 million clocks of a tick.
#   sim/board.sh -c "connect; ticks 20; shot build/shots/board.png"          on rtl/top/clawd_top.sv
#   sim/board.sh --netlist vivado/out/TAG/netlist.v -c "..."                 on the circuit that Vivado made as well (vivado/remote.sh tag=TAG netlist=1):
#                                                                            all pins of both have to agree at every clock
# The RTL then runs with the program that the netlist was built with. Commands: docs/spec/SIMULATION.md, without those that look into the chip.
set -u
cd "$(dirname "$0")/.." || exit 2
NET=; CMDS=; JOBS=${JOBS:-4}
while [ $# -gt 0 ]; do case $1 in --netlist) NET=$2; shift 2 ;; -c) CMDS=$2; shift 2 ;; *) echo "unknown option $1" >&2; exit 2 ;; esac; done
mkdir -p build/board build/shots
ROOT=$PWD; AT=$ROOT; [ -n "$NET" ] && AT=$ROOT/$(dirname "$NET")          # the folder with mem/
make_() {                                           # name, sources
  local d=build/board/$1; shift
  if [ -x $d/Vpins ] && [ -z "$(find mem rtl sim/clawd_sim.cpp sim/models $NET -newer $d/Vpins | head -1)" ]; then return; fi
  verilator --cc --exe --build -O3 --x-assign fast --x-initial fast -Wno-fatal -Wno-lint -Wno-style -Wno-TIMESCALEMOD -j "$JOBS" --output-split 20000 \
    -CFLAGS "-O2 -march=native -std=c++17 -DBOARD" -Isim/inc --Mdir $d --top-module pins "$@" sim/models/xilinx_cells.v sim/models/pins.sv "$PWD/sim/clawd_sim.cpp" >$d.log 2>&1 \
    || { grep -E "rror" $d.log | head -20; tail -3 $d.log; return 1; }
}
libs=(); for d in common core engines video term io top; do libs+=(-y rtl/$d); done
play() { (cd "$AT" && "$ROOT/build/board/$1/Vpins" -c "pins $ROOT/build/board/$1.pins; $(sed -E "s#(shot|gif) +([^ ;]*/)?([^ ;]+)#\1 $ROOT/\2$1_\3#g" <<<"$CMDS")") >build/board/$1.txt 2>&1; }
{ make_ rtl "${libs[@]}" +libext+.sv rtl/gen/regs_pkg.sv rtl/gen/isa_pkg.sv rtl/clawd_pkg.sv && play rtl; } & a=$!
b=; [ -n "$NET" ] && { { make_ net "$NET" && play net; } & b=$!; }
wait $a; ra=$?; rb=0; [ -n "$b" ] && { wait $b; rb=$?; }
for n in rtl ${NET:+net}; do echo "== $n"; cat build/board/$n.txt; grep -E "^(shot|gif) " build/board/$n.txt | while read -r l; do python3 sim/shot.py $l; done; done
[ $ra = 0 ] && [ $rb = 0 ] || exit 1
[ -z "$NET" ] && exit 0
python3 - build/board/rtl.pins build/board/net.pins <<'PY'
import sys
from array import array
names = ["serial line"] + [f"led[{i}]" for i in range(4)] + [f"rgb {c}{i}" for c in "rgb" for i in range(4)] + ["flash select", "flash clock", "flash data"]
# The first 64 clocks do not count: until the reset has gone through, the RTL model has zeros where the chip has its power-up values.
def load(p):
    v = array("Q", open(p, "rb").read())
    k = next((i for i, x in enumerate(v) if x >> 20 >= 64), len(v))
    return array("Q", [64 << 20 | v[k - 1] & 0xFFFFF]) + v[k:]
a, b = map(load, sys.argv[1:])
n = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
if n < max(len(a), len(b)):
    x, y = (v[n] if n < len(v) else 0 for v in (a, b))
    print(f"FAILED: the first {n} changes agree; then RTL at clock {x >> 20}: {x & 0xFFFFF:05x}, netlist at clock {y >> 20}: {y & 0xFFFFF:05x}")
    sys.exit(1)
count = {}
for x, y in zip(a, a[1:]):
    d = (x ^ y) & 0xFFFFF
    while d:
        k = d & -d; d ^= k; count[k] = count.get(k, 0) + 1
print(f"PASS: {n} changes of {len(names)} pins in {a[-1] >> 20} clocks, all at the same clock:", ", ".join(f"{names[k.bit_length() - 1]} {v}" for k, v in sorted(count.items())))
PY
