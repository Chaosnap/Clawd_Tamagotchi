#!/usr/bin/env bash
# Builds the bitstream on another computer that has Vivado, and brings the results back.
#   vivado/remote.sh [key=value ...]     options of vivado/build.tcl, e.g. tag=first synth_only=1, or tag=en mem=build/m_en
#   vivado/remote.sh --attach TAG        wait again for a build that is still running there
#   vivado/remote.sh --stop TAG          stop a build
# Needs .remote.env (see sim/remote.sh) with one more line, the folder of the Vivado version there:
#   CLAWD_VIVADO=/path/to/Vivado
# Everything stays inside CLAWD_DIR, Vivado's own settings and temporary files too, and runs at the lowest priority.
# The build does not depend on the connection. The board is never touched from there.
set -u
cd "$(dirname "$0")/.." || exit 2
[ -f .remote.env ] || { echo "no .remote.env, see the header of sim/remote.sh" >&2; exit 2; }
. ./.remote.env
case "${CLAWD_DIR:-}" in */ClawdOS) ;; *) echo "CLAWD_DIR must end in /ClawdOS" >&2; exit 2 ;; esac
[ -n "${CLAWD_VIVADO:-}" ] || { echo "CLAWD_VIVADO is not set in .remote.env" >&2; exit 2; }
ssh_opt=(-o BatchMode=yes -o ConnectTimeout=15 -o ServerAliveInterval=30)
run() { ssh "${ssh_opt[@]}" "$CLAWD_HOST" "cd '$CLAWD_DIR' && $1"; }

tag=""
case "${1:-}" in
  --attach) tag=$2 ;;
  --stop)   run "[ -f 'vivado/out/$2/pid' ] && kill -- -\$(cat 'vivado/out/$2/pid') && echo stopped"; exit ;;
  *)
    memdir=mem
    for a in "$@"; do case $a in tag=*) tag=${a#tag=} ;; mem=*) memdir=${a#mem=} ;; esac; done
    [ -d "$memdir" ] || { echo "there is no folder $memdir" >&2; exit 2; }
    [ -n "$tag" ] || { tag=remote; set -- "$@" tag=remote; }
    # A copy of the sources for this build alone, so that later changes do not disturb it
    src=.tmp/build_$tag
    run "[ ! -f 'vivado/out/$tag/pid' ] || [ -f 'vivado/out/$tag/done' ]" || { echo "a build called '$tag' is still running there; use another tag, --attach or --stop" >&2; exit 1; }
    run "mkdir -p '$src' 'vivado/out/$tag' && rm -f 'vivado/out/$tag/done'"
    rsync -rltR --delete -e "ssh ${ssh_opt[*]}" rtl mem $([ "$memdir" = mem ] || echo "$memdir") constraints vivado/build.tcl "$CLAWD_HOST:$CLAWD_DIR/$src/" || exit 2
    args=$(printf '%q ' "$@")
    run "cat > 'vivado/out/$tag/run.sh'" <<END
#!/usr/bin/env bash
echo \$\$ > '$CLAWD_DIR/vivado/out/$tag/pid'
source '$CLAWD_VIVADO/settings64.sh'
export HOME='$CLAWD_DIR/.tmp/vivado_home' TMPDIR='$CLAWD_DIR/.tmp' TMP='$CLAWD_DIR/.tmp' TEMP='$CLAWD_DIR/.tmp' XILINX_LOCAL_USER_DATA=no
mkdir -p "\$HOME"
cd '$CLAWD_DIR/$src'
nice -n 19 vivado -mode batch -nojournal -nolog -notrace -source vivado/build.tcl -tclargs $args out='$CLAWD_DIR/vivado/out/$tag'
echo \$? > '$CLAWD_DIR/vivado/out/$tag/done'
END
    run "setsid nohup bash 'vivado/out/$tag/run.sh' > 'vivado/out/$tag/vivado.txt' 2>&1 < /dev/null &" || exit 2
    ;;
esac

out="vivado/out/$tag"
until run "test -f '$out/done'"; do sleep 15; done
rc=$(run "cat '$out/done'")
mkdir -p "$out"
rsync -rlt --exclude '*.dcp' --exclude mem --exclude run.sh --exclude pid --exclude done -e "ssh ${ssh_opt[*]}" "$CLAWD_HOST:$CLAWD_DIR/$out/" "$out/"
grep -E "^ERROR|CRITICAL WARNING" "$out/vivado.txt" | sort | uniq -c | sort -rn | head -40
[ -f "$out/summary.txt" ] && cat "$out/summary.txt"
exit "${rc:-1}"
