#!/usr/bin/env bash
# shop10 lane smoke harness (plan notes/decisions/rust_port/shop09_next_plan.md section 4.2; Sol r3 should-fix 6). NOT
# the production launcher, and it does not loosen it: the production launcher
# (notes/decisions/rust_port/shop10/build/launch_mac.sh) has no profile switch and keeps its +1,000,000 budget. This
# harness binds its own short-budget profile and runs the same lane code (scripts/shop10_mac_lanes.sh), so the same
# recovery and attempt-counting code is exercised.
#   bash notes/decisions/rust_port/shop10/build/smoke_lanes.sh start [K ...]   lanes side by side (default K = 1 2 3)
#   bash notes/decisions/rust_port/shop10/build/smoke_lanes.sh recover K        the one recovery of copy K
#   bash notes/decisions/rust_port/shop10/build/smoke_lanes.sh check K          the smoke checks of copy K (smoke_check.py)
# It runs in the clone that holds it, which must sit under ~/jru/shop10_work/ (never ~/jru/shop10_run or
# ~/jru/wt_launch); the clone's runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_sK/final.zip and
# runs/jackdaw_0.2.3/drift_states/sK.npz are links to the frozen files, checked against
# notes/decisions/rust_port/shop05/start_models.sha256.
# Smoke profile (bound here, not taken from the environment): LANE_STEPS=102400 GATE_EVERY=50000, and the production
# recipe values NENVS=5 TORCH_THREADS=2 NATIVE_THREADS=4. Gates at START + 50k and + 100k, untrunk on the final.
# T_smoke = START + 102,400 = START + 40 x 2,560. Without a recovery the final counter is T_smoke; after the recovery
# from checkpoint counter C it is C + 2,560 x ceil((T_smoke - C) / 2,560). `recover K` writes that expected value, with
# C read from the checkpoint's sidecar, to logs/shop10/smoke_expected_sK.txt before the lane starts.
# The same entry refusals as production (LANE_STEPS, GATE_EVERY, NENVS, TORCH_THREADS, NATIVE_THREADS, ALLOW_RESTART,
# RECOVER), so the profile cannot be changed from outside either. DRY=1: every check, the commands, no child.
set -euo pipefail
for v in LANE_STEPS GATE_EVERY NENVS TORCH_THREADS NATIVE_THREADS ALLOW_RESTART RECOVER; do
  eval "isset=\${$v+x}"
  if [ -n "$isset" ]; then echo "refuse: $v is set in the environment; the smoke profile is bound in this file. Unset it." >&2; exit 2; fi
done
usage() { echo "usage: smoke_lanes.sh start [K ...] | smoke_lanes.sh recover K | smoke_lanes.sh check K" >&2; exit 2; }
[ "$#" -ge 1 ] || usage
CMD=$1; shift
case "$CMD" in
  start) LANES=${*:-1 2 3} ;;
  recover|check) [ "$#" -eq 1 ] || usage; LANES=$1 ;;
  *) usage ;;
esac
for k in $LANES; do case "$k" in 1|2|3) ;; *) echo "refuse: copy $k is not 1, 2 or 3" >&2; exit 2 ;; esac; done
MODULE=a64713100c134368ddf360bf8a3bb3ddb236151253da72703b782fe4e5b26061
NATIVE_TREE=b41afca8c4e682ee1e5788da1b560d391d0160ac
PY=$HOME/jru/shop10_work/module/venv/bin/python
RUNS=runs/jackdaw_0.2.3+scoreapi.597d581
STARTS=notes/decisions/rust_port/shop05/start_models.sha256
SMOKE_STEPS=102400
B=2560
LANE_ENV="LANE_STEPS=$SMOKE_STEPS GATE_EVERY=50000 NENVS=5 TORCH_THREADS=2 NATIVE_THREADS=4"   # the smoke profile
die() { echo "refuse: $*" >&2; exit 1; }

cd "$(dirname "$0")/../../../../.."
HERE=$(pwd -P)
case "$HERE/" in "$HOME/jru/shop10_work/"*) ;; *) die "the smoke runs only in a clone under $HOME/jru/shop10_work/ (here: $HERE)" ;; esac
if [ "$CMD" = check ]; then exec "$PY" notes/decisions/rust_port/shop10/build/smoke_check.py "$LANES" --smoke-steps "$SMOKE_STEPS" --rollout "$B"; fi
mkdir -p logs/shop10
mkdir logs/shop10/smoke.lock 2> /dev/null || die "another smoke harness is running (logs/shop10/smoke.lock)"
trap 'rmdir logs/shop10/smoke.lock' EXIT
[ -z "$(git status --porcelain)" ] || { git status --porcelain >&2; die "smoke clone not clean"; }
[ "$(git rev-parse HEAD:native)" = "$NATIVE_TREE" ] || die "native tree $(git rev-parse HEAD:native) is not $NATIVE_TREE"
shasum -a 256 -c "$STARTS" || die "start models or drift states differ from $STARTS"
[ -x "$PY" ] || die "no interpreter at $PY"
GOT=$("$PY" -c 'import hashlib; from balatro_native import _native; print(hashlib.sha256(open(_native.__file__,"rb").read()).hexdigest())') \
  || die "$PY cannot import balatro_native"
[ "$GOT" = "$MODULE" ] || die "module $GOT is not $MODULE"
GOTRUNS="runs/jackdaw_$("$PY" -c 'from importlib.metadata import version; print(version("jackdaw"))')"
[ "$GOTRUNS" = "$RUNS" ] || die "run folder $GOTRUNS is not $RUNS"
for f in "$RUNS"/* "$RUNS"/.[!.]*; do
  [ -e "$f" ] || [ -L "$f" ] || continue
  case "${f##*/}" in shop04c_s1|shop04c_s2|shop04c_s3|shop10v_*) ;; *) die "$RUNS holds ${f##*/}" ;; esac
done
"$PY" scripts/machine.py

REC=""
if [ "$CMD" = start ]; then
  for k in $LANES; do
    for f in "$RUNS"/shop10v_s"$k" "$RUNS"/shop10v_s"$k".* "$RUNS"/shop10v_s"$k"_*; do [ ! -e "$f" ] || die "copy $k is not fresh: $f"; done
  done
else
  k=$LANES
  d="$RUNS/shop10v_s$k"
  [ ! -e "$d.recovery_attempt" ] || die "copy $k: a recovery was already attempted ($d.recovery_attempt: $(head -n 1 "$d.recovery_attempt")); one recovery per copy, so the copy stops and the thread goes to the owner (plan section 6)"
  [ ! -e "$d.lock" ] || die "copy $k is locked ($d.lock): its lane is running"
  [ ! -e "$d/final.zip" ] || die "copy $k has final.zip: nothing to recover"
  n=""
  for f in "$d"/ckpt/ppo_*_steps.json; do
    [ -e "$f" ] || continue
    m=${f##*/ppo_}; m=${m%_steps.json}
    if [ -e "$d/ckpt/ppo_${m}_steps.zip" ] && { [ -z "$n" ] || [ "$m" -gt "$n" ]; }; then n=$m; fi
  done
  [ -n "$n" ] || die "copy $k has no finished checkpoint: nothing to recover"
  START=$(unzip -p "$RUNS/shop04c_s$k/final.zip" data | "$PY" -c 'import json, sys; print(int(json.load(sys.stdin)["num_timesteps"]))')
  C=$("$PY" -c 'import json, sys; print(int(json.load(open(sys.argv[1]))["num_timesteps"]))' "$d/ckpt/ppo_${n}_steps.json")
  T=$((START + SMOKE_STEPS))
  [ "$C" -le "$T" ] || die "checkpoint counter $C is past T_smoke $T"
  EXPECT=$((C + B * ((T - C + B - 1) / B)))
  LINE="$(date -u +%FT%TZ) copy $k START $START T_smoke $T checkpoint ppo_${n}_steps C $C B $B expected_final $EXPECT (written before the recovery)"
  echo "$LINE"
  if [ -z "${DRY:-}" ]; then ( set -C; echo "$LINE" > "logs/shop10/smoke_expected_s$k.txt" ) || die "logs/shop10/smoke_expected_s$k.txt exists"; fi
  REC="RECOVER=1"
fi

ATTEMPT=$(date -u +%Y%m%dT%H%M%SZ)
UNSET="-u LANE_STEPS -u GATE_EVERY -u NENVS -u TORCH_THREADS -u NATIVE_THREADS -u ALLOW_RESTART -u DRY -u RECOVER"
WRAP='echo "running $ATTEMPT pid $$ $(date -u +%FT%TZ)" > "$STATUS"; rc=0; scripts/shop10_mac_lanes.sh shop10v "$K" || rc=$?; echo "LANE_EXIT $rc"; echo "exit $rc $ATTEMPT $(date -u +%FT%TZ)" > "$STATUS"; exit "$rc"'
if [ -n "${DRY:-}" ]; then
  for k in $LANES; do echo "DRY smoke lane $k: env $UNSET $LANE_ENV NATIVE=1 PY=$PY MODULE_SHA256=$MODULE K=$k${REC:+ $REC} nohup caffeinate -i bash -c '$WRAP'"; done
  echo "DRY: every check passed; no lane started"
  exit 0
fi
set -C
for k in $LANES; do : > "logs/shop10/smoke_lane_${k}_$ATTEMPT.out" || die "smoke_lane_${k}_$ATTEMPT.out exists"; done
set +C
echo "smoke $ATTEMPT $CMD lanes $LANES${REC:+ $REC} repo $(git rev-parse HEAD) native_tree $(git rev-parse HEAD:native) module $GOT profile $LANE_ENV load $(sysctl -n vm.loadavg)" >> logs/shop10/smoke_launch.txt
for k in $LANES; do
  env $UNSET $LANE_ENV NATIVE=1 PY="$PY" MODULE_SHA256="$MODULE" K="$k" ATTEMPT="$ATTEMPT" \
      STATUS="logs/shop10/smoke_lane_${k}_$ATTEMPT.status" $REC \
      nohup caffeinate -i bash -c "$WRAP" >> "logs/shop10/smoke_lane_${k}_$ATTEMPT.out" 2>&1 &
  echo "smoke lane $k attempt $ATTEMPT pid $! out logs/shop10/smoke_lane_${k}_$ATTEMPT.out status logs/shop10/smoke_lane_${k}_$ATTEMPT.status" | tee -a logs/shop10/smoke_launch.txt
done
