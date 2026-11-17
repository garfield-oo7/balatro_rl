#!/usr/bin/env bash
# shop10 production launch on the Mac (notes/decisions/rust_port/shop09_next_plan.md sections 3 "Launcher and recovery"
# and 6; pre-registration notes/decisions/rust_port/shop10/preregistration.md). One policy: refuse, then pass fixed
# values. Run the production clone's own copy (~/jru/shop10_run/notes/.../launch_mac.sh; any other copy refuses, Sol code r1
# finding 1); it works in that dedicated run clone (never ~/jru/wt_launch):
#   bash notes/decisions/rust_port/shop10/build/launch_mac.sh FROZEN_SHA start [K ...]   three lanes (default K = 1 2 3)
#   bash notes/decisions/rust_port/shop10/build/launch_mac.sh FROZEN_SHA recover K        the one crash recovery of copy K
#   DRY=1 ... (either command)                          every check, every command printed, exit 0 before any child
#
# Refusals at entry, before anything else: LANE_STEPS, GATE_EVERY, NENVS, TORCH_THREADS, NATIVE_THREADS, ALLOW_RESTART
# or RECOVER set in the environment (a smoke or recipe override never reaches production; the short-budget smoke has its
# own harness, notes/decisions/rust_port/shop10/build/smoke_lanes.sh). Preflight (both commands): HEAD is the frozen
# commit, the checkout is clean, HEAD:native is the native tree b41afca8, notes/decisions/rust_port/shop10/freeze.sha256
# is present, non-empty and verified, the shop04c finals and the drift states match
# notes/decisions/rust_port/shop05/start_models.sha256, PY is the shop10 module venv and its _native.abi3.so is a6471310,
# the run folder is runs/jackdaw_0.2.3+scoreapi.597d581 and holds only shop04c_s1..3 and shop10v_* entries, and
# scripts/machine.py is printed. Each lane gets the frozen recipe values explicitly, under env -u: LANE_STEPS=1000000
# GATE_EVERY=250000 NENVS=5 TORCH_THREADS=2 NATIVE_THREADS=4 (scripts/shop10_mac_lanes.sh adds --obs-version v2).
# `start` refuses if any shop10v_sK artefact of a requested copy exists (run folder, .gates, lock, recovery_attempt,
# recovery_reconciled, stopped folder) or any shop10v gate has fired. `recover K` refuses if the copy's recovery_attempt
# exists (one recovery per copy, plan section 6), if it is locked or stopped or a gate fired, and unless the copy has a
# finished checkpoint and no final.zip; it sets RECOVER=1 for that one lane, and the lane enforces the attempt limit.
# Logs, the per-launch out and status files, launch.txt and launch.lock under logs/shop10/. Each lane runs under
# nohup caffeinate -i; its out file ends with LANE_EXIT <rc>, and logs/shop10/lane_K_<attempt>.status holds
# "running <attempt> pid <pid> <time>" then "exit <rc> <attempt> <time>".
# Shop08's launcher (notes/decisions/rust_port/shop08/build/launch_mac.sh) is the pattern; this one adds the entry
# refusals, the run clone, the native tree, the run-folder listing, the artefact refusals, `recover K` and its own DRY.
set -euo pipefail
for v in LANE_STEPS GATE_EVERY NENVS TORCH_THREADS NATIVE_THREADS ALLOW_RESTART RECOVER; do
  eval "isset=\${$v+x}"
  if [ -n "$isset" ]; then
    echo "refuse: $v is set in the environment; the production launcher takes no overrides (plan section 3). Unset it." >&2
    exit 2
  fi
done
usage() { echo "usage: launch_mac.sh FROZEN_SHA start [K ...] | launch_mac.sh FROZEN_SHA recover K" >&2; exit 2; }
[ "$#" -ge 2 ] || usage
FROZEN=$1; CMD=$2; shift 2
case "$CMD" in
  start) LANES=${*:-1 2 3} ;;
  recover) [ "$#" -eq 1 ] || usage; LANES=$1 ;;
  *) usage ;;
esac
SEEN=" "
for k in $LANES; do
  case "$k" in 1|2|3) ;; *) echo "refuse: copy $k is not 1, 2 or 3" >&2; exit 2 ;; esac
  case "$SEEN" in *" $k "*) echo "refuse: copy $k named twice" >&2; exit 2 ;; esac
  SEEN="$SEEN$k "
done
MODULE=a64713100c134368ddf360bf8a3bb3ddb236151253da72703b782fe4e5b26061   # the frozen _native.abi3.so sha256 (module built from bab6960)
NATIVE_TREE=b41afca8c4e682ee1e5788da1b560d391d0160ac                       # git rev-parse HEAD:native of the module's source
PY=$HOME/jru/shop10_work/module/venv/bin/python                            # the frozen module venv
CLONE=$HOME/jru/shop10_run                                                 # the dedicated production run clone
RUNS=runs/jackdaw_0.2.3+scoreapi.597d581
FZ=notes/decisions/rust_port/shop10/freeze.sha256
STARTS=notes/decisions/rust_port/shop05/start_models.sha256
LANE_ENV="LANE_STEPS=1000000 GATE_EVERY=250000 NENVS=5 TORCH_THREADS=2 NATIVE_THREADS=4"   # the frozen recipe values
SELF="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2> /dev/null && pwd -P)/$(basename "${BASH_SOURCE[0]}")"   # the file bash is running
die() { echo "refuse: $*" >&2; exit 1; }

cd "$CLONE" 2> /dev/null || die "no production run clone at $CLONE"
# Sol code r1 finding 1: the executing launcher must be the production clone's own file, which the checks below bind to
# the frozen commit (clean checkout, freeze.sha256); a stale or edited copy elsewhere refuses before any lock, log or child.
[ "$SELF" = "$(pwd -P)/notes/decisions/rust_port/shop10/build/launch_mac.sh" ] || die "this launcher is $SELF, not the production clone's $(pwd -P)/notes/decisions/rust_port/shop10/build/launch_mac.sh; run that file"
mkdir -p logs/shop10
mkdir logs/shop10/launch.lock 2> /dev/null || die "another launcher is running (logs/shop10/launch.lock)"
trap 'rmdir logs/shop10/launch.lock' EXIT
[ "$(git rev-parse HEAD)" = "$(git rev-parse --verify --quiet "$FROZEN^{commit}")" ] || die "HEAD $(git rev-parse HEAD) is not the frozen commit $FROZEN"
[ -z "$(git status --porcelain)" ] || { git status --porcelain >&2; die "checkout not clean"; }
[ "$(git rev-parse HEAD:native)" = "$NATIVE_TREE" ] || die "native tree $(git rev-parse HEAD:native) is not $NATIVE_TREE"
[ -s "$FZ" ] || die "$FZ is missing or empty: the pre-registration is not frozen"
shasum -a 256 -c "$FZ" || die "files differ from the frozen hashes ($FZ)"
shasum -a 256 -c "$STARTS" || die "start models or drift states differ from the frozen hashes ($STARTS)"
[ -x "$PY" ] || die "no interpreter at $PY"
GOT=$("$PY" -c 'import hashlib; from balatro_native import _native; print(hashlib.sha256(open(_native.__file__,"rb").read()).hexdigest())') \
  || die "$PY cannot import balatro_native"
[ "$GOT" = "$MODULE" ] || die "module $GOT is not $MODULE"
GOTRUNS="runs/jackdaw_$("$PY" -c 'from importlib.metadata import version; print(version("jackdaw"))')"
[ "$GOTRUNS" = "$RUNS" ] || die "run folder $GOTRUNS is not the registered $RUNS"
for f in "$RUNS"/* "$RUNS"/.[!.]*; do
  [ -e "$f" ] || [ -L "$f" ] || continue
  case "${f##*/}" in shop04c_s1|shop04c_s2|shop04c_s3|shop10v_*) ;; *) die "$RUNS holds ${f##*/}: the run clone holds only the shop04c start models and shop10v artefacts" ;; esac
done
"$PY" scripts/machine.py

artefacts() {                       # artefacts K: every shop10v_sK artefact (run folder, .gates, lock, attempt, stopped)
  local f
  for f in "$RUNS"/shop10v_s"$1" "$RUNS"/shop10v_s"$1".* "$RUNS"/shop10v_s"$1"_*; do [ -e "$f" ] && echo "$f"; done
  return 0
}
fired() { local f; for f in "$RUNS"/shop10v_gate_*.fired; do [ -e "$f" ] && echo "$f"; done; return 0; }

[ -z "$(fired)" ] || die "a shop10v gate has fired: $(fired | tr '\n' ' ')(plan section 6: the thread goes to the owner)"
REC=""
if [ "$CMD" = start ]; then
  for k in $LANES; do
    [ -z "$(artefacts "$k")" ] || die "copy $k is not fresh: $(artefacts "$k" | tr '\n' ' ')"
  done
else
  k=$LANES
  d="$RUNS/shop10v_s$k"
  [ ! -e "$d.recovery_attempt" ] || die "copy $k: a recovery was already attempted ($d.recovery_attempt: $(head -n 1 "$d.recovery_attempt")); one recovery per copy, so the copy stops and the thread goes to the owner (plan section 6)"
  [ ! -e "$d.lock" ] || die "copy $k is locked ($d.lock, pid $(cat "$d.lock/pid" 2>/dev/null)): its lane is running"
  ! compgen -G "$RUNS/shop10v_s${k}_stopped_*" > /dev/null || die "copy $k has a stopped folder (plan section 6)"
  [ ! -e "$d/final.zip" ] || die "copy $k has final.zip: nothing to recover"
  n=""
  for f in "$d"/ckpt/ppo_*_steps.json; do
    [ -e "$f" ] || continue
    m=${f##*/ppo_}; m=${m%_steps.json}
    if [ -e "$d/ckpt/ppo_${m}_steps.zip" ] && { [ -z "$n" ] || [ "$m" -gt "$n" ]; }; then n=$m; fi
  done
  [ -n "$n" ] || die "copy $k has no finished checkpoint: nothing to recover"
  echo "copy $k recovers from $d/ckpt/ppo_${n}_steps.zip"
  REC="RECOVER=1"
fi

ATTEMPT=$(date -u +%Y%m%dT%H%M%SZ)
UNSET="-u LANE_STEPS -u GATE_EVERY -u NENVS -u TORCH_THREADS -u NATIVE_THREADS -u ALLOW_RESTART -u DRY -u RECOVER"
WRAP='echo "running $ATTEMPT pid $$ $(date -u +%FT%TZ)" > "$STATUS"; rc=0; scripts/shop10_mac_lanes.sh shop10v "$K" || rc=$?; echo "LANE_EXIT $rc"; echo "exit $rc $ATTEMPT $(date -u +%FT%TZ)" > "$STATUS"; exit "$rc"'
if [ -n "${DRY:-}" ]; then
  for k in $LANES; do
    echo "DRY lane $k: env $UNSET $LANE_ENV NATIVE=1 PY=$PY MODULE_SHA256=$MODULE K=$k ATTEMPT=$ATTEMPT STATUS=logs/shop10/lane_${k}_$ATTEMPT.status${REC:+ $REC} nohup caffeinate -i bash -c '$WRAP' >> logs/shop10/lane_${k}_$ATTEMPT.out 2>&1 &"
  done
  echo "DRY: every check passed; no lane started"
  exit 0
fi
set -C                              # noclobber: creating an out file that exists fails
for k in $LANES; do : > "logs/shop10/lane_${k}_$ATTEMPT.out" || die "lane_${k}_$ATTEMPT.out exists"; done
set +C
{ echo "launch $ATTEMPT $CMD lanes $LANES${REC:+ $REC} repo $(git rev-parse HEAD) native_tree $(git rev-parse HEAD:native) module $GOT recipe $LANE_ENV load $(sysctl -n vm.loadavg)"
  shasum -a 256 "$RUNS"/shop04c_s{1,2,3}/final.zip; } >> logs/shop10/launch.txt
for k in $LANES; do
  env $UNSET $LANE_ENV NATIVE=1 PY="$PY" MODULE_SHA256="$MODULE" K="$k" ATTEMPT="$ATTEMPT" \
      STATUS="logs/shop10/lane_${k}_$ATTEMPT.status" $REC \
      nohup caffeinate -i bash -c "$WRAP" >> "logs/shop10/lane_${k}_$ATTEMPT.out" 2>&1 &
  echo "lane $k attempt $ATTEMPT pid $! out logs/shop10/lane_${k}_$ATTEMPT.out status logs/shop10/lane_${k}_$ATTEMPT.status" | tee -a logs/shop10/launch.txt
done
