#!/usr/bin/env bash
# Runs a command on a simulation host instead of this computer.
#   sim/remote.sh sim/lint.sh             copy the project there, run the command, show its output
#   sim/remote.sh -g build/shots -- CMD   also bring a result folder back afterwards
# The host is set in .remote.env (not part of the repository):
#   CLAWD_HOST=user@host   CLAWD_DIR=/absolute/folder/ClawdOS   CLAWD_JOBS=8
# Everything stays inside CLAWD_DIR, temporary files included, and runs at the lowest priority.
set -u
cd "$(dirname "$0")/.." || exit 2
[ -f .remote.env ] || { echo "no .remote.env, see the header of sim/remote.sh" >&2; exit 2; }
. ./.remote.env
case "${CLAWD_DIR:-}" in */ClawdOS) ;; *) echo "CLAWD_DIR must end in /ClawdOS" >&2; exit 2 ;; esac
get=()
while [ $# -gt 0 ]; do
  case $1 in -g) get+=("$2"); shift 2 ;; --) shift; break ;; *) break ;; esac
done
ssh_opt=(-o BatchMode=yes -o ConnectTimeout=15)
rsync -rlt --delete --exclude /build --exclude /.tmp --exclude /.git --exclude /.remote.env --exclude /vivado/out --exclude __pycache__ \
  -e "ssh ${ssh_opt[*]}" ./ "$CLAWD_HOST:$CLAWD_DIR/" || exit 2
cmd=$(printf '%q ' "$@")
[ $# -eq 1 ] && cmd=$1
ssh "${ssh_opt[@]}" "$CLAWD_HOST" "cd '$CLAWD_DIR' && mkdir -p .tmp build && export TMPDIR=\$PWD/.tmp TMP=\$PWD/.tmp TEMP=\$PWD/.tmp XDG_CACHE_HOME=\$PWD/.tmp PYTHONDONTWRITEBYTECODE=1 LC_ALL=C.UTF-8 JOBS=${CLAWD_JOBS:-4}; nice -n 19 bash -c $(printf '%q' "$cmd")"
rc=$?
for g in ${get[@]+"${get[@]}"}; do
  mkdir -p "$g" && rsync -rlt -e "ssh ${ssh_opt[*]}" "$CLAWD_HOST:$CLAWD_DIR/$g/" "$g/"
done
exit $rc
