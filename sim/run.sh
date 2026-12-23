#!/usr/bin/env bash
# Builds what has changed and plays scenarios on the real RTL. See docs/spec/SIMULATION.md.
#   sim/run.sh A.txt B.txt ...  |  sim/run.sh -c "connect; ticks 60; shot build/shots/a.png" [-c "..."]  |  sim/run.sh -     (commands from stdin)
# Several scenarios run side by side (at most $JOBS), each on a chip of its own.
#   --lang zh|en   language of the scripts (default en)      --game FILE.pin   another main program      --trace FILE.fst   record waves
# On the simulation host:  sim/remote.sh -g build/shots -- sim/run.sh A.txt B.txt
set -u
cd "$(dirname "$0")/.." || exit 2
LANG_=en; GAME=game/main.pin; TRACE=; jobs_=(); JOBS=${JOBS:-4}
while [ $# -gt 0 ]; do
  case $1 in --lang) LANG_=$2; shift 2 ;; --game) GAME=$2; shift 2 ;; --trace) TRACE=$2; shift 2 ;; -c) jobs_+=("-c $2"); shift 2 ;; *) jobs_+=("$1"); shift ;; esac
done
mkdir -p build/shots build/runs
python3 tools/pinch.py "$GAME" --lang "$LANG_" --mem mem --build build >build/pinch.log 2>&1 || { cat build/pinch.log; exit 1; }
head -1 build/pinch.log
python3 sim/symtab.py || exit 1
DIR=build/sim; [ -n "$TRACE" ] && DIR=build/simtrace
if [ ! -x $DIR/Vclawd_core ] || [ -n "$(find rtl sim/clawd_sim.cpp sim/public.vlt sim/inc -newer $DIR/Vclawd_core 2>/dev/null | head -1)" ]; then
  libs=(); for d in common core engines video term io top; do libs+=(-y rtl/$d); done
  verilator --cc --exe --build -O3 --x-assign fast --x-initial fast --assert -Wno-fatal -Wno-lint -Wno-style -Wno-TIMESCALEMOD -j "$JOBS" ${TRACE:+--trace-fst} \
    -CFLAGS "-O3 -march=native -std=c++17" -Isim/inc "${libs[@]}" +libext+.sv --Mdir $DIR --top-module clawd_core \
    sim/public.vlt rtl/gen/regs_pkg.sv rtl/gen/isa_pkg.sv rtl/clawd_pkg.sv rtl/top/clawd_core.sv "$PWD/sim/clawd_sim.cpp" >$DIR.log 2>&1 \
    || { grep -E "rror" $DIR.log | head -20; tail -5 $DIR.log; exit 1; }
fi
play() {                                            # one scenario; pictures are drawn afterwards
  local a=("$1") rc; case $1 in "-c "*) a=(-c "${1#-c }") ;; esac
  $DIR/Vclawd_core ${TRACE:+--trace "$TRACE"} "${a[@]}"; rc=$?
  return $rc
}
draw() { grep -E "^(shot|gif) " "$1" | while read -r l; do python3 sim/shot.py $l; done; }
if [ ${#jobs_[@]} -eq 1 ]; then
  out=build/runs/one.$$; play "${jobs_[0]}" | tee $out; rc=${PIPESTATUS[0]}; draw $out; rm -f $out; exit $rc
fi
rc=0; pids=(); n=0
for j in "${jobs_[@]}"; do
  while [ "$(jobs -rp | wc -l)" -ge "$JOBS" ]; do sleep 0.1; done
  ( play "$j" >build/runs/$n.log 2>&1; r=$?; draw build/runs/$n.log; exit $r ) & pids+=($!); n=$((n + 1))
done
for i in "${!pids[@]}"; do
  wait "${pids[$i]}" || rc=1
  printf '== %s\n' "$(printf '%s' "${jobs_[$i]}" | head -c 90 | tr '\n' ' ')"; cat build/runs/$i.log
done
exit $rc
