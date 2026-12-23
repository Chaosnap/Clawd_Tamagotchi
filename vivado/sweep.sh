#!/usr/bin/env bash
# Studies how far the design scales. Run inside the Vivado container, from the project folder.
#   vivado/sweep.sh            clock sweep at the default size, then larger worlds at 80 MHz
#   vivado/sweep.sh clock      only the clock sweep          vivado/sweep.sh size   only sizes
# Every build takes a while; results are collected in vivado/out/sweep.txt.
set -u
cd "$(dirname "$0")/.." || exit 1
mode=${1:-all}
run() { vivado -mode batch -nojournal -nolog -source vivado/build.tcl -tclargs "$@" tag="sweep_$(echo "$*" | tr ' =' '__')" >/dev/null 2>&1; }
if [ "$mode" != size ];  then for c in 80 90 100 110 120; do echo "clk=$c"; run clk=$c; done; fi
if [ "$mode" != clock ]; then
  for s in "n_part=256 n_life=128" "n_part=1024 n_life=384" "n_part=1024 n_life=512"; do echo "$s"; run clk=80 $s; done
fi
: > vivado/out/sweep.txt
for f in vivado/out/sweep_*/summary.txt; do { echo "== $(basename "$(dirname "$f")")"; grep -E '^(clk|n_part|n_life|WNS|Fmax|FF|DSP|RAMB)' "$f"; } >> vivado/out/sweep.txt; done
cat vivado/out/sweep.txt
