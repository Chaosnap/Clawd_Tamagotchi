#!/usr/bin/env bash
# Builds and runs the self-checking testbenches (Verilator), several at a time.
#   tb/run.sh               all of them            tb/run.sh mem sys_ctrl     only tb_mem.sv, tb_sys_ctrl.sv
# A testbench passes if it prints a line starting with PASS and none starting with FAIL.
# On another machine:  sim/remote.sh tb/run.sh
cd "$(dirname "$0")/.." || exit 2
JOBS=${JOBS:-4}
OUT=build/tb; mkdir -p $OUT
PKG="rtl/gen/regs_pkg.sv rtl/gen/isa_pkg.sv rtl/clawd_pkg.sv"
if [ $# -gt 0 ]; then names=("$@"); else names=(); for f in tb/tb_*.sv; do n=${f#tb/tb_}; names+=("${n%.sv}"); done; fi
one() {
  n=$1; log=$OUT/$n.log
  libs=(); for d in common core engines video term io top; do libs+=(-y rtl/$d); done
  extra=(); case $n in clawd_top) extra=(sim/models/xilinx_prims.sv);; flash_ctrl) extra=(sim/models/spi_flash.sv);; esac
  if ! verilator --binary --timing --assert -O3 -Wno-fatal -Wno-lint -Wno-style -Wno-TIMESCALEMOD -Wno-WIDTH -j 2 \
       -Isim/inc -Itb "${libs[@]}" +libext+.sv --Mdir $OUT/$n --top-module tb_$n $PKG "${extra[@]+"${extra[@]}"}" tb/tb_$n.sv >$log 2>&1; then
    echo "FAIL  $n (does not build)"; grep -E '%Error|error:' $log | head -12; return
  fi
  run=($OUT/$n/Vtb_$n); [ -f tb/${n}_test.py ] && run=(python3 tb/${n}_test.py $OUT/$n/Vtb_$n)   # programs and expected values from Python
  s=$(date +%s); timeout 600 "${run[@]}" >>$log 2>&1; rc=$?; e=$(( $(date +%s) - s ))
  if [ $rc = 0 ] && grep -q '^PASS' $log && ! grep -q '^FAIL' $log; then echo "ok    $n (${e} s)  $(grep '^PASS' $log | tail -1 | cut -c6-)"
  else echo "FAIL  $n (rc $rc)"; grep -vE '^(make|g\+\+|echo|ccache|ar |ranlib|rm |cp |/usr)' $log | tail -25; fi
}
export -f one; export OUT PKG
printf '%s\n' "${names[@]}" | xargs -P "$JOBS" -I{} bash -c 'one {}' | tee $OUT/summary.txt
! grep -q '^FAIL' $OUT/summary.txt
