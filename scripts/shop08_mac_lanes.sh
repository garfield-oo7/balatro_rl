#!/usr/bin/env bash
# shop08 (notes/decisions/shop08_plan.md section 3.8; pre-registration notes/decisions/rust_port/shop08/preregistration.md):
# training lane for shop08c (control: shop05c's recipe from the shop04c finals) or shop08r (+ agent joker swaps in the
# shop: --shop-swaps, from the migrated start model) on the native route, made for the MacBook (bash 3.2, no systemd:
# launch under nohup + caffeinate).
#
#   PY=<module venv python> MODULE_SHA256=<frozen digest> scripts/shop08_mac_lanes.sh RUN K [K ...]
#                                                   RUN = shop08c or shop08r
#
# A copy of scripts/shop05_mac_lanes.sh (the shop05 record stays as it ran) with these changes only (plan 3.8):
# - RUN is shop08c or shop08r; logs under logs/shop08/;
# - shop08r adds --shop-swaps and starts (--init-from) from $SHOP08R_INIT_DIR/shop08r_init_sK.zip (default
#   $HOME/jru/shop08_work/migrated_am1, the AM1-calibrated zips); the lane refuses to start unless that zip's sha256 equals the line for
#   shop08r_init_sK.zip in notes/decisions/rust_port/shop08/start_models.sha256 and its step counter equals the shop04c
#   zip's. START is read from the shop04c zip for both arms; untrunk is against the shop04c final for both arms;
# - PY is required, never defaulted; the lane refuses to start unless $PY imports balatro_native and the sha256 of
#   balatro_native/_native.abi3.so equals $MODULE_SHA256 (required; the frozen digest);
# - the stop check is the S2 variant of plan section 4 T: shop02_checks.py stop ... --s2-noswap control (shop08c) or
#   treatment (shop08r), at the gates and in the final readout.
# shop05's header, for the rest:
# A copy of scripts/shop04_mac_lanes.sh (the shop04 record stays as it ran) with these changes only:
# - start model runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_sK/final.zip (--init-from; a new folder RUN_sK beside it);
# - START is each start model's own step counter, read from the zip (shop04c_s1/s3 3,003,392, shop04c_s2 3,002,992 after
#   its crash recovery): the trainer anchors the milestones at the start zip's counter, so one nominal START for all
#   copies would name checkpoints the gates never find. TOTAL = START + LANE_STEPS (1,000,000; a smoke sets less);
# - shop05m adds --am-rule (scripts/shop_search_rule.SearchLayer); no Spectral layer, no pack rules;
# - logs under logs/shop05/.
# Everything else is shop04's: milestones START + k x 50k, gates at START + 250k / 500k / 750k and on final.zip (the
# inverse trunk gate against the start model, update health in the first 500k, stop rules S1-S3 from the run's own
# reference window START + (20k, 50k]), RUN_sK.gates/, fired gates (RUN_gate_<name>.fired, RUN_sK_stopped_<step>,
# .waived after an amendment row), ALLOW_RESTART, locks RUN_sK.lock, kill_tree, DRY=1. Crash recovery: RECOVER=1
# resumes the latest milestone checkpoint into the same run (the AM counters are per shop visit; a recovery restarts
# episodes, so there is no sidecar).
set -euo pipefail
set -m                              # job control: the trainer gets its own process group (its forkserver and env
                                    # workers inherit it), so stopping the lane kills the whole tree
cd "$(dirname "$0")/.."
RUN=${1:?usage: shop08_mac_lanes.sh RUN K [K ...]}; shift
[ "$#" -ge 1 ] || { echo "usage: shop08_mac_lanes.sh RUN K [K ...]"; exit 2; }
case "$RUN" in shop08c|shop08r) ;; *) echo "RUN must be shop08c or shop08r"; exit 2 ;; esac
NATIVE=1
: "${PY:?PY is required (the shop08 module venv python); it is never defaulted}"
: "${MODULE_SHA256:?MODULE_SHA256 is required (the frozen sha256 of balatro_native/_native.abi3.so)}"
RUNS=runs/jackdaw_0.2.3
DRIFT_STATES=runs/jackdaw_0.2.3/drift_states    # recorded once on the official wheel, read on either route
if [ -n "$NATIVE" ]; then
  "$PY" -c "import balatro_native" 2> /dev/null || { echo "NATIVE=1 but $PY cannot import balatro_native"; exit 2; }
  RUNS="runs/jackdaw_$("$PY" -c 'from importlib.metadata import version; print(version("jackdaw"))')"
fi
sha_of() { "$PY" -c 'import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' "$1"; }
SO=$("$PY" -c 'import balatro_native._native as m; print(m.__file__)') || { echo "cannot locate balatro_native._native in $PY"; exit 2; }
GOT=$(sha_of "$SO") || { echo "cannot hash $SO"; exit 2; }
[ "$GOT" = "$MODULE_SHA256" ] || { echo "module $SO sha256 $GOT is not MODULE_SHA256 $MODULE_SHA256: refuse to start"; exit 2; }
SHOP08R_INIT_DIR=${SHOP08R_INIT_DIR:-$HOME/jru/shop08_work/migrated_am1}
START_SHAS=notes/decisions/rust_port/shop08/start_models.sha256   # <sha256>  shop08r_init_sK.zip  parent <shop04c sha256>
START=""                           # per copy, from its start model (start_of); TOTAL = START + LANE_STEPS
TOTAL=""
LANE_STEPS=${LANE_STEPS:-1000000}  # LANE_STEPS and GATE_EVERY: smoke only (shorter run, gates every 50k)
GATE_EVERY=${GATE_EVERY:-250000}
LOG=logs/shop08/${RUN}_lanes.log
NENVS=${NENVS:-5}
TORCH_THREADS=${TORCH_THREADS:-2}
if [ -n "$NATIVE" ]; then VEC="--native --native-threads ${NATIVE_THREADS:-4}"; else VEC="--subproc"; fi
TRAIN="--shop-actions --discard-menu --actions 640 --seed-in-prefix $VEC --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs $NENVS --torch-threads $TORCH_THREADS"
S2ARM=control
if [ "$RUN" = shop08r ]; then TRAIN="$TRAIN --shop-swaps"; S2ARM=treatment; fi
mkdir -p logs/shop08 "$RUNS"
export OMP_NUM_THREADS=1            # env workers single-threaded; the learner's threads come from --torch-threads

say() { if [ -n "${DRY:-}" ]; then echo "$*"; else echo "$(date -u +%FT%TZ) [$RUN $$] $*" >> "$LOG"; fi; }

for f in "$RUNS"/${RUN}_gate_*.fired; do
  [ -e "$f" ] || continue
  if [ -e "${f%.fired}.waived" ]; then say "gate file $f waived (amendment): continue"; continue; fi
  say "gate file $f present: stop ($(cat "$f"))"; exit 0
done

kill_tree() {                       # kill_tree PID: the trainer's process group (forkserver, env workers, resource tracker)
  kill -TERM -- "-$1" 2>/dev/null || true
  local i=0
  while kill -0 -- "-$1" 2>/dev/null && [ "$i" -lt 10 ]; do sleep 1; i=$((i + 1)); done
  kill -KILL -- "-$1" 2>/dev/null || true
}

nap() { sleep "$1" & wait $! || true; }   # an interruptible sleep: a TERM to the lane runs its trap at once

unlock() { rm -f "$RUNS/$1.lock/pid"; rmdir "$RUNS/$1.lock" 2>/dev/null || true; }

fire() { echo "$2" > "$RUNS/${RUN}_gate_$1.fired"; say "GATE $1 FIRED: $2"; }

GATES=""                            # the current seed's gates/ folder
check() {                           # check NAME CMD...: 0 passes; 3 fires (returns 3); 4 = not logged yet, retried;
  local name=$1 out rc tries=0; shift   # anything else is a broken check and stops the lane
  if [ -e "$GATES/$name.pass" ]; then return 0; fi
  if [ -e "$RUNS/${RUN}_gate_$name.waived" ]; then say "check $name waived"; touch "$GATES/$name.pass"; return 0; fi
  while :; do
    rc=0
    out=$("$@" 2>> "logs/shop08/checks.err") || rc=$?
    if [ "$rc" -ne 4 ]; then break; fi
    tries=$((tries + 1))
    if [ "$tries" -gt 60 ]; then say "check $name: records still not flushed after 60 min"; exit 1; fi
    nap 60
  done
  echo "$out" >> logs/shop08/checks.jsonl
  if [ "$rc" -eq 0 ]; then say "check $name passes"; touch "$GATES/$name.pass"; return 0; fi
  if [ "$rc" -eq 3 ]; then fire "$name" "$out"; return 3; fi
  say "check $name broken (exit $rc): $out"; exit 1
}

drift() {                           # drift K MODEL TAG: monitoring only, never stops the lane
  [ -e "$DRIFT_STATES/s$1.npz" ] || return 0
  $PY scripts/hand_drift.py --model "$2" --k "$1" --out "logs/shop08/drift_${RUN}_s$1_$3.json" \
      >> logs/shop08/drift.log 2>&1 || say "drift readout s$1 $3 failed (monitoring only)"
}

gates_at() {                        # gates_at K STEP ZIP: the run's gates for one model; 3 if one fired
  local k=$1 step=$2 ck=$3 base="$RUNS/shop04c_s$1/final.zip" dir="$RUNS/${RUN}_s$1"
  check "untrunk_s${k}_$step" $PY scripts/shop02_checks.py untrunk "$base" "$ck" || return 3
  check "health_s${k}_$step" $PY scripts/shop02_checks.py health "$dir" "$step" "$START" || return 3
  if [ ! -e "$GATES/drift_$step.done" ]; then drift "$k" "$ck" "$step"; touch "$GATES/drift_$step.done"; fi
  check "stop_s${k}_$step" $PY scripts/shop02_checks.py stop "$dir" "$step" "$START" --s2-noswap "$S2ARM" || return 3
}

stop_seed() {                       # stop_seed NAME DIR STEP: a gate fired
  if [ -n "${TRAINER:-}" ]; then kill_tree "$TRAINER"; wait "$TRAINER" 2>/dev/null || true; fi
  mv "$2" "$RUNS/${1}_stopped_$3"
  mv "$2.gates" "$RUNS/${1}_stopped_$3.gates" 2>/dev/null || true
  unlock "$1"
  trap - EXIT INT TERM
  say "seed stopped: $1 at $3 (folder ${1}_stopped_$3); the lane stops for diagnosis"
  exit 0
}

start_of() {                        # start_of ZIP: the model's step counter (SB3 zip, "data" -> num_timesteps)
  unzip -p "$1" data | $PY -c 'import json, sys; print(int(json.load(sys.stdin)["num_timesteps"]))'
}

latest_ckpt() {                     # latest_ckpt DIR: the highest milestone with a finished save (.json), or nothing
  local f n best=""
  for f in "$1"/ckpt/ppo_*_steps.json; do
    [ -e "$f" ] || continue
    n=${f##*/ppo_}; n=${n%_steps.json}
    if [ -e "$1/ckpt/ppo_${n}_steps.zip" ] && { [ -z "$best" ] || [ "$n" -gt "$best" ]; }; then best=$n; fi
  done
  echo "$best"
}

train() {                           # train K: one seed under the watcher
  local k=$1 name="${RUN}_s$1" dir="$RUNS/${RUN}_s$1" base="$RUNS/shop04c_s$1/final.zip" from how ck t
  local want n got init_start
  if [ -e "$dir.gates/lane_done" ]; then say "$name done: skip"; return 0; fi
  if compgen -G "$RUNS/${name}_stopped_*" > /dev/null && [ -z "${ALLOW_RESTART:-}" ]; then
    say "$name has a stopped folder: not trained again without ALLOW_RESTART=1 and an amendment row"; exit 1
  fi
  [ -e "$base" ] || { say "start model $base missing"; exit 1; }
  START=$(start_of "$base") || { say "cannot read the step counter of $base"; exit 1; }   # both arms: the shop04c zip's
  TOTAL=$((START + LANE_STEPS))
  from=$base
  if [ "$RUN" = shop08r ]; then     # the migrated start model: frozen sha256 and the shop04c step counter, or no start
    from="$SHOP08R_INIT_DIR/shop08r_init_s$k.zip"
    [ -e "$from" ] || { say "start model $from missing"; exit 1; }
    [ -e "$START_SHAS" ] || { say "$START_SHAS missing: refuse to start $name"; exit 1; }
    n=$(awk -v f="shop08r_init_s$k.zip" '$2 == f' "$START_SHAS" | wc -l | tr -d ' ')
    [ "$n" = 1 ] || { say "$START_SHAS has $n lines for shop08r_init_s$k.zip (need exactly 1): refuse to start $name"; exit 1; }
    want=$(awk -v f="shop08r_init_s$k.zip" '$2 == f {print $1}' "$START_SHAS")
    got=$(sha_of "$from") || { say "cannot hash $from"; exit 1; }
    [ "$got" = "$want" ] || { say "$from sha256 $got is not the frozen $want: refuse to start $name"; exit 1; }
    init_start=$(start_of "$from") || { say "cannot read the step counter of $from"; exit 1; }
    [ "$init_start" = "$START" ] || { say "$from step counter $init_start is not $base's $START: refuse to start $name"; exit 1; }
  fi
  if [ -e "$dir/final.zip" ]; then how=final
  elif compgen -G "$dir/ckpt/*.zip" > /dev/null; then
    ck=$(latest_ckpt "$dir")
    if [ -z "${RECOVER:-}" ] || [ -z "$ck" ]; then
      say "$name has checkpoints but no final.zip: interrupted; log the crash amendment, then rerun with RECOVER=1"; exit 1
    fi
    how=recover
  else how=fresh
  fi
  if [ -n "${DRY:-}" ]; then
    case $how in
      fresh) echo "next train $name: --init-from $from --timesteps $TOTAL $TRAIN" ;;
      recover) echo "next recover $name: --resume $dir/ckpt/ppo_${ck}_steps.zip --timesteps $TOTAL $TRAIN" ;;
      final) echo "next final gates $name" ;;
    esac
    exit 0
  fi
  if ! mkdir "$RUNS/$name.lock" 2>/dev/null; then
    say "$name locked by another lane (pid $(cat "$RUNS/$name.lock/pid" 2>/dev/null)): skip"; return 0
  fi
  echo $$ > "$RUNS/$name.lock/pid"
  TRAINER=""
  TLOG="logs/shop08/$name.log"
  [ "$how" = recover ] && TLOG="logs/shop08/$name.resume.log"
  trap 'if [ -n "$TRAINER" ]; then kill_tree "$TRAINER"; fi; unlock "'"$name"'"' EXIT
  trap 'exit 130' INT TERM
  if [ "$how" = fresh ]; then
    say "start train $name from $from to $TOTAL ($TRAIN)"
    $PY scripts/train_ppo_baseline.py --init-from "$from" $TRAIN --timesteps "$TOTAL" --seed "$k" --run-name "$name" \
        >> "$TLOG" 2>&1 &
    TRAINER=$!
  elif [ "$how" = recover ]; then
    say "RECOVER $name from $dir/ckpt/ppo_${ck}_steps.zip to $TOTAL ($TRAIN)"
    $PY scripts/train_ppo_baseline.py --resume "$dir/ckpt/ppo_${ck}_steps.zip" $TRAIN --timesteps "$TOTAL" --seed "$k" \
        --run-name "$name" >> "$TLOG" 2>&1 &
    TRAINER=$!
  fi
  mkdir -p "$dir.gates"
  GATES="$dir.gates"
  local required=""                 # the milestone gates this run must pass: every target at or below TOTAL
  for t in $((START + GATE_EVERY)) $((START + 2 * GATE_EVERY)) $((START + 3 * GATE_EVERY)); do
    if [ "$t" -le "$TOTAL" ]; then required="$required $t"; fi
  done
  for t in $required; do
    while [ ! -e "$dir/ckpt/ppo_${t}_steps.json" ]; do
      if [ -z "$TRAINER" ] || ! kill -0 "$TRAINER" 2>/dev/null; then break; fi
      nap 60
    done
    if [ ! -e "$dir/ckpt/ppo_${t}_steps.json" ]; then    # fail closed: a required gate that cannot run is not a pass
      say "$name: no checkpoint at required milestone $t; its gates cannot run (Sol r2 finding 1)"; exit 1
    fi
    gates_at "$k" "$t" "$dir/ckpt/ppo_${t}_steps.zip" || stop_seed "$name" "$dir" "$t"
  done
  if [ -n "$TRAINER" ]; then
    if ! wait "$TRAINER"; then say "train $name exited with an error: see logs/shop08/$name*.log"; exit 1; fi
    TRAINER=""
  fi
  [ -e "$dir/final.zip" ] || { say "$name: no final.zip after training"; exit 1; }
  say "trained $name: $(tail -n 1 "$TLOG" 2>/dev/null)"
  check "untrunk_s${k}_final" $PY scripts/shop02_checks.py untrunk "$base" "$dir/final.zip" || stop_seed "$name" "$dir" final
  if [ ! -e "$GATES/drift_final.done" ]; then drift "$k" "$dir/final.zip" final; touch "$GATES/drift_final.done"; fi
  $PY scripts/shop02_checks.py stop "$dir" "$TOTAL" "$START" --s2-noswap "$S2ARM" >> logs/shop08/checks.jsonl 2>> logs/shop08/checks.err || true  # readout, not a stop rule
  local g missing=""                # lane_done only with every required gate's pass record
  for t in $required final; do
    for g in untrunk health stop; do
      if [ "$t" = final ] && [ "$g" != untrunk ]; then continue; fi
      [ -e "$GATES/${g}_s${k}_$t.pass" ] || missing="$missing ${g}_s${k}_$t"
    done
  done
  if [ -n "$missing" ]; then say "$name: gates without a pass record:$missing; not done"; exit 1; fi
  touch "$GATES/lane_done"
  unlock "$name"
  trap - EXIT INT TERM
  say "done $name"
}

for k in "$@"; do train "$k"; done
say "lane finished: $RUN seeds $*"
