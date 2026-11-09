#!/usr/bin/env bash
# First Rust campaign (notes/decisions/rust_port/first_campaign/plan.md): training lane for shop03 or its control
# shop02x on jackdaw 0.2.3, made for the MacBook (bash 3.2, no systemd: launch under nohup + caffeinate, see below).
#
#   scripts/shop03_mac_lanes.sh RUN K [K ...]        RUN = shop03 (hand play unfrozen) or shop02x (trunk frozen)
#
# Per seed K, one after another: warm start from runs/shop02_sK/final.zip (--init-from, a new folder
# runs/jackdaw_0.2.3/RUN_sK; the step counter continues from START = 1,001,472, so --timesteps 2001472 trains 1M more).
# The trainer saves at the milestones START + k x 50k whatever the env count (ckpt/ppo_<milestone>_steps.zip, with a
# .json written after the zip). A watcher runs the gates at START + 250k / 500k / 750k and on final.zip:
#   shop03:  inverse trunk gate (fires if hand play has not moved: a silent freeze), update health (first 500k; it
#            waits until the update metrics are flushed), stop rules S1-S3 from the run's own reference window
#   shop02x: the shop02 trunk gate (fires if hand play moved), stop rules S1-S3
#   both:    the hand-play drift readout (monitoring only, scripts/hand_drift.py)
# Each passed gate leaves runs/jackdaw_0.2.3/RUN_sK.gates/<name>.pass (beside the run folder, which only the trainer
# creates), so a gate never runs twice and never gets skipped. A seed is done only when its final gates pass
# (RUN_sK.gates/lane_done), not merely when final.zip exists.
#
# Fired gate: writes runs/jackdaw_0.2.3/RUN_gate_<name>.fired, renames the seed folder RUN_sK_stopped_<step> and stops
# the lane. After an amendment row, add RUN_gate_<name>.waived beside the .fired file (both are kept as the record);
# the lane then treats that gate as passed. A stopped seed trains again only with ALLOW_RESTART=1.
# Crash recovery (campaign_protocol.md step 5), under the watcher: a seed with checkpoints and no final.zip is
# refused unless RECOVER=1, which resumes its latest milestone checkpoint into the same run (the manifest keeps the
# first launch and appends the recovery; shop02x keeps --freeze-trunk) and runs every gate not yet passed, including
# gates at milestones before the checkpoint. Log the crash amendment row first.
# Locks: runs/jackdaw_0.2.3/RUN_sK.lock (mkdir, the lane's pid inside), so two lanes never train one seed; after a
# reboot remove stale locks. Stopping the lane (kill -TERM <pid in the lock>) kills the trainer's whole process group. DRY=1 prints the next step and exits.
#
# Launch on the Mac (from the mirror's root); the Linux-side watcher reads the log:
#   nohup caffeinate -i scripts/shop03_mac_lanes.sh shop03 1 3 > logs/first_campaign/lane_a.out 2>&1 &
# Sizes: NENVS (default 5) env workers + TORCH_THREADS (default 2) learner threads per lane, from the step-4 measurement.
# NENVS is part of the recipe (a rollout is NENVS x 512 steps): keep 5 on both routes.
# NATIVE=1 (opt-in; owner Q10): the native Rust env (--native, one process per copy, NATIVE_THREADS stepping threads,
# default 4) instead of --subproc workers; PY defaults to the native venv (~/jru/native_obs/int/venv) and must import
# balatro_native. Runs then go to runs/jackdaw_<installed jackdaw version>/ (0.2.3+scoreapi.597d581 on that venv), the
# trainer's own folder; the drift states stay in runs/jackdaw_0.2.3/drift_states. Measured (build_notes): 673 steps/s
# for one copy, 456-459 per copy for three side by side, at 5 envs, 2 learner threads, 4 native threads.
set -euo pipefail
set -m                              # job control: the trainer gets its own process group (its forkserver and env
                                    # workers inherit it), so stopping the lane kills the whole tree
cd "$(dirname "$0")/.."
RUN=${1:?usage: shop03_mac_lanes.sh RUN K [K ...]}; shift
[ "$#" -ge 1 ] || { echo "usage: shop03_mac_lanes.sh RUN K [K ...]"; exit 2; }
case "$RUN" in shop03|shop02x) ;; *) echo "RUN must be shop03 or shop02x"; exit 2 ;; esac
NATIVE=${NATIVE:-}
if [ -n "$NATIVE" ] && [ -z "${PY:-}" ]; then PY="$HOME/jru/native_obs/int/venv/bin/python"; fi
if [ -z "${PY:-}" ]; then
  for p in "$HOME/jru/venvs/py-rust023/bin/python" "$HOME/.cache/jdvenvs/py-rust023/bin/python"; do
    if [ -x "$p" ]; then PY=$p; break; fi
  done
fi
: "${PY:?no py-rust023 interpreter found; set PY}"
RUNS=runs/jackdaw_0.2.3
DRIFT_STATES=runs/jackdaw_0.2.3/drift_states    # recorded once on the official wheel, read on either route
if [ -n "$NATIVE" ]; then
  "$PY" -c "import balatro_native" 2> /dev/null || { echo "NATIVE=1 but $PY cannot import balatro_native"; exit 2; }
  RUNS="runs/jackdaw_$("$PY" -c 'from importlib.metadata import version; print(version("jackdaw"))')"
fi
START=1001472                       # shop02's finals: 489 rollouts of 2,048 (shop03_facts.md section 1)
TOTAL=${LANE_TOTAL:-2001472}       # LANE_TOTAL and GATE_EVERY: acceptance smoke only (shorter run, gates every 50k)
GATE_EVERY=${GATE_EVERY:-250000}
LOG=logs/first_campaign/${RUN}_lanes.log
NENVS=${NENVS:-5}
TORCH_THREADS=${TORCH_THREADS:-2}
if [ -n "$NATIVE" ]; then VEC="--native --native-threads ${NATIVE_THREADS:-4}"; else VEC="--subproc"; fi
TRAIN="--shop-actions --discard-menu --actions 640 --seed-in-prefix $VEC --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs $NENVS --torch-threads $TORCH_THREADS"
if [ "$RUN" = shop02x ]; then TRAIN="$TRAIN --freeze-trunk"; fi
mkdir -p logs/first_campaign "$RUNS"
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
    out=$("$@" 2>> "logs/first_campaign/checks.err") || rc=$?
    if [ "$rc" -ne 4 ]; then break; fi
    tries=$((tries + 1))
    if [ "$tries" -gt 60 ]; then say "check $name: records still not flushed after 60 min"; exit 1; fi
    nap 60
  done
  echo "$out" >> logs/first_campaign/checks.jsonl
  if [ "$rc" -eq 0 ]; then say "check $name passes"; touch "$GATES/$name.pass"; return 0; fi
  if [ "$rc" -eq 3 ]; then fire "$name" "$out"; return 3; fi
  say "check $name broken (exit $rc): $out"; exit 1
}

drift() {                           # drift K MODEL TAG: monitoring only, never stops the lane
  [ -e "$DRIFT_STATES/s$1.npz" ] || return 0
  $PY scripts/hand_drift.py --model "$2" --k "$1" --out "logs/first_campaign/drift_${RUN}_s$1_$3.json" \
      >> logs/first_campaign/drift.log 2>&1 || say "drift readout s$1 $3 failed (monitoring only)"
}

gates_at() {                        # gates_at K STEP ZIP: the run's gates for one model; 3 if one fired
  local k=$1 step=$2 ck=$3 base="runs/shop02_s$1/final.zip" dir="$RUNS/${RUN}_s$1"
  if [ "$RUN" = shop03 ]; then
    check "untrunk_s${k}_$step" $PY scripts/shop02_checks.py untrunk "$base" "$ck" || return 3
    check "health_s${k}_$step" $PY scripts/shop02_checks.py health "$dir" "$step" "$START" || return 3
  else
    check "trunk_s${k}_$step" $PY scripts/shop02_checks.py trunk "$base" "$ck" || return 3
  fi
  if [ ! -e "$GATES/drift_$step.done" ]; then drift "$k" "$ck" "$step"; touch "$GATES/drift_$step.done"; fi
  check "stop_s${k}_$step" $PY scripts/shop02_checks.py stop "$dir" "$step" "$START" || return 3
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
  local k=$1 name="${RUN}_s$1" dir="$RUNS/${RUN}_s$1" from="runs/shop02_s$1/final.zip" how ck t
  if [ -e "$dir.gates/lane_done" ]; then say "$name done: skip"; return 0; fi
  if compgen -G "$RUNS/${name}_stopped_*" > /dev/null && [ -z "${ALLOW_RESTART:-}" ]; then
    say "$name has a stopped folder: not trained again without ALLOW_RESTART=1 and an amendment row"; exit 1
  fi
  [ -e "$from" ] || { say "start model $from missing"; exit 1; }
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
  TLOG="logs/first_campaign/$name.log"
  [ "$how" = recover ] && TLOG="logs/first_campaign/$name.resume.log"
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
    if ! wait "$TRAINER"; then say "train $name exited with an error: see logs/first_campaign/$name*.log"; exit 1; fi
    TRAINER=""
  fi
  [ -e "$dir/final.zip" ] || { say "$name: no final.zip after training"; exit 1; }
  say "trained $name: $(tail -n 1 "$TLOG" 2>/dev/null)"
  if [ "$RUN" = shop03 ]; then
    check "untrunk_s${k}_final" $PY scripts/shop02_checks.py untrunk "$from" "$dir/final.zip" || stop_seed "$name" "$dir" final
  else
    check "trunk_s${k}_final" $PY scripts/shop02_checks.py trunk "$from" "$dir/final.zip" || stop_seed "$name" "$dir" final
  fi
  if [ ! -e "$GATES/drift_final.done" ]; then drift "$k" "$dir/final.zip" final; touch "$GATES/drift_final.done"; fi
  $PY scripts/shop02_checks.py stop "$dir" "$TOTAL" "$START" >> logs/first_campaign/checks.jsonl 2>> logs/first_campaign/checks.err || true  # readout, not a stop rule
  local g missing=""                # lane_done only with every required gate's pass record
  for t in $required final; do
    if [ "$RUN" = shop03 ]; then
      for g in untrunk health stop; do
        if [ "$t" = final ] && [ "$g" != untrunk ]; then continue; fi
        [ -e "$GATES/${g}_s${k}_$t.pass" ] || missing="$missing ${g}_s${k}_$t"
      done
    else
      for g in trunk stop; do
        if [ "$t" = final ] && [ "$g" != trunk ]; then continue; fi
        [ -e "$GATES/${g}_s${k}_$t.pass" ] || missing="$missing ${g}_s${k}_$t"
      done
    fi
  done
  if [ -n "$missing" ]; then say "$name: gates without a pass record:$missing; not done"; exit 1; fi
  touch "$GATES/lane_done"
  unlock "$name"
  trap - EXIT INT TERM
  say "done $name"
}

for k in "$@"; do train "$k"; done
say "lane finished: $RUN seeds $*"
