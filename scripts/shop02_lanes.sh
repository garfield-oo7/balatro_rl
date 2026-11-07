#!/usr/bin/env bash
# shop02 pipeline (notes/decisions/shop02_preregistration.md): PPO on the shop head of runs/shop01b_sK/final.zip, trunk
# frozen, lr 1e-4, entropy 0.01, run10's reward; seeds 1, 2, 3 one after another. Usage: scripts/shop02_lanes.sh
#   per seed: train 1M (watcher beside it: at 250k / 500k / 750k the trunk gate, stop rules S1-S3 and the drift readout;
#   a fired check stops the trainer) -> trunk gate on final.zip -> drift readout at 1M -> plain greedy row -> arm A panel
#   (own shop, events) -> derive shop02c / shop02c3 (mass / ln 3 sell rule) and their plain rows
#   then: extension decision from the training curves (scripts/shop02_checks.py extend; written before the primary runs)
#   -> primary (shop02 minus shop01b), vs C, readouts -> if the rule says extend: each seed 1M -> 2M into runs/shop02_sK_2M
#   (same watcher at 1.25M / 1.5M / 1.75M), its plain row.
# Steps are skipped when their output exists, so a restarted unit resumes; an interrupted training needs the crash
# recovery of notes/campaign_protocol.md step 5 (--resume from the last checkpoint, --freeze-trunk again) by hand.
# A fired check writes runs/shop02_gate_<name>.fired, renames the seed folder runs/shop02_sK_stopped_<step> and stops the
# unit; it runs again only after an amendment row (removes the file or adds .waived). runs/shop02_lanes.lock (mkdir)
# stops two units; after a reboot remove the stale lock first. DRY=1 prints the next step and exits.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.balatro/bin/python
RUNS=runs
DATA=data/shop02
LOG=logs/shop02_lanes.log
WORKERS=5                     # owner: 5 workers for this thread (7 Nov); training = 4 envs + the learner's turn
ENTRY="entry 42"
TRAIN="--shop-actions --discard-menu --actions 640 --seed-in-prefix --subproc --freeze-trunk --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 4 --torch-threads 4"
mkdir -p logs/shop02 "$DATA"

say() { if [ -n "${DRY:-}" ]; then echo "$*"; else echo "$(date -u +%FT%TZ) $*" >> "$LOG"; fi; }

for f in "$RUNS"/shop02_gate_*.fired; do
  if [ -e "$f" ]; then say "gate file $f present: stop ($(cat "$f"))"; exit 0; fi
done
if [ -z "${DRY:-}" ]; then
  if ! mkdir "$RUNS/shop02_lanes.lock" 2>/dev/null; then say "locked by another unit: stop"; exit 0; fi
  trap 'rmdir "$RUNS/shop02_lanes.lock"' EXIT
fi

run() {                       # run NAME MARKER CMD...: skip when MARKER exists
  local name=$1 marker=$2; shift 2
  if [ -e "$marker" ]; then return 0; fi
  if [ -n "${DRY:-}" ]; then echo "next $name: $*"; exit 0; fi
  say "start $name"
  "$@" >> "logs/shop02/$name.log" 2>&1
  say "done $name: $(tail -n 1 "logs/shop02/$name.log")"
}

fire() {                      # fire NAME MSG
  echo "$2" > "$RUNS/shop02_gate_$1.fired"
  say "GATE $1 FIRED: $2"
}

check() {                     # check NAME CMD...: 0 passes; 3 fires (returns 3); else a broken check stops the unit
  local name=$1 out rc=0; shift
  if [ -e "$RUNS/shop02_gate_$name.waived" ]; then say "check $name waived"; return 0; fi
  out=$("$@" 2>> "logs/shop02/checks.err") || rc=$?
  echo "$out" >> logs/shop02/checks.jsonl
  if [ "$rc" -eq 0 ]; then say "check $name passes"; return 0; fi
  if [ "$rc" -eq 3 ]; then fire "$name" "$out"; return 3; fi
  say "check $name broken (exit $rc): $out"; exit 1
}

# at_checkpoint K RUN DIRS STEP: trunk gate, stop rules, drift readout for one checkpoint; 3 if a check fired
at_checkpoint() {
  local k=$1 run=$2 dirs=$3 step=$4 ck="$RUNS/$2/ckpt/ppo_$4_steps.zip"
  check "trunk_s${k}_$step" $PY scripts/shop02_checks.py trunk "$RUNS/shop01b_s$k/final.zip" "$ck" || return 3
  $PY logs/shop02/drift_readout.py --model "$ck" --k "$k" --out "$DATA/drift_s${k}_$step.json" >> logs/shop02/drift.log 2>&1 \
    || say "drift readout s$k $step failed (monitoring only)"
  check "stop_s${k}_$step" $PY scripts/shop02_checks.py stop "$dirs" "$step" || return 3
}

# first_ckpt RUN TARGET: the step of the first checkpoint at or past TARGET, or nothing. Checkpoints sit every 50k steps
# from the run's start: 250000, ... in the 1M run, 1051472, ... in the extension (the 1M run ends at 1,001,472 =
# 489 x 2,048; freeze review change 1), so the watcher takes the first one at or past each target
first_ckpt() {
  local f n best=""
  for f in "$RUNS/$1"/ckpt/ppo_*_steps.zip; do
    [ -e "$f" ] || continue
    n=${f##*/ppo_}; n=${n%_steps.zip}
    if [ "$n" -ge "$2" ] && { [ -z "$best" ] || [ "$n" -lt "$best" ]; }; then best=$n; fi
  done
  echo "$best"
}

# train K RUN FROM TOTAL DIRS TARGETS...: the trainer under a watcher that runs at_checkpoint at the first checkpoint
# at or past each target step. A seed with checkpoints but no final.zip was interrupted: the unit refuses it (crash
# recovery is by hand, protocol step 5, and a hand-run resume has no watcher: run shop02_checks.py trunk and stop by
# hand and log them). A seed with a stopped folder is never trained again unless SHOP02_ALLOW_RESTART=1 (review change 3).
train() {
  local k=$1 run=$2 from=$3 total=$4 dirs=$5; shift 5
  local targets=("$@")
  [ -e "$RUNS/$run/final.zip" ] && return 0
  if compgen -G "$RUNS/${run}_stopped_*" > /dev/null && [ -z "${SHOP02_ALLOW_RESTART:-}" ]; then
    say "$run has a stopped folder: not trained again without SHOP02_ALLOW_RESTART=1 and an amendment row"; exit 1
  fi
  if compgen -G "$RUNS/$run/ckpt/*.zip" > /dev/null; then
    say "$run has checkpoints but no final.zip: interrupted; recover by hand (protocol step 5), then restart the unit"; exit 1
  fi
  if [ -n "${DRY:-}" ]; then echo "next train $run: --resume $from --timesteps $total"; exit 0; fi
  say "start train $run from $from to $total"
  $PY scripts/train_ppo_baseline.py --resume "$from" $TRAIN --timesteps "$total" --seed "$k" --run-name "$run" \
      >> "logs/shop02/$run.log" 2>&1 &
  TRAINER=$!
  local pid=$TRAINER i=0 fired="" n
  trap 'kill "$TRAINER" 2>/dev/null; rmdir "$RUNS/shop02_lanes.lock" 2>/dev/null' EXIT    # review suggestion 7
  while [ "$i" -lt "${#targets[@]}" ]; do
    n=$(first_ckpt "$run" "${targets[$i]}")
    if [ -n "$n" ]; then
      sleep 20                # the checkpoint file is written; let the save finish
      if ! at_checkpoint "$k" "$run" "$dirs" "$n"; then fired=$n; break; fi
      i=$((i + 1))
    elif ! kill -0 "$pid" 2>/dev/null; then break
    else sleep 60
    fi
  done
  if [ -n "$fired" ]; then
    kill "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
    mv "$RUNS/$run" "$RUNS/${run}_stopped_$fired"
    say "seed stopped: $run at $fired (folder ${run}_stopped_$fired); the unit stops for diagnosis"
    exit 0
  fi
  if [ "$i" -lt "${#targets[@]}" ]; then say "watcher: the trainer ended before checkpoint ${targets[$i]}"; fi
  wait "$pid" || { say "train $run exited with an error: see logs/shop02/$run.log"; exit 1; }
  trap 'rmdir "$RUNS/shop02_lanes.lock" 2>/dev/null' EXIT
  say "done train $run: $(tail -n 1 "logs/shop02/$run.log")"
}

for k in 1 2 3; do
  train "$k" "shop02_s$k" "$RUNS/shop01b_s$k/final.zip" 1000000 "$RUNS/shop02_s$k" 250000 500000 750000
  [ -n "${DRY:-}" ] || check "trunk_s${k}_final" $PY scripts/shop02_checks.py trunk "$RUNS/shop01b_s$k/final.zip" "$RUNS/shop02_s$k/final.zip" || exit 0
  run "drift_s${k}_1M" "$DATA/drift_s${k}_1000000.json" $PY logs/shop02/drift_readout.py --model "$RUNS/shop02_s$k/final.zip" --k "$k" --out "$DATA/drift_s${k}_1000000.json"
  [ -n "${DRY:-}" ] || $PY scripts/shop02_checks.py stop "$RUNS/shop02_s$k" 1000000 >> logs/shop02/checks.jsonl 2>> logs/shop02/checks.err || true   # readout at 1M, not a stop rule
done
# the extension decision: training curves only, written before the primary or any panel row is read
# written to .tmp and moved on success, so a failed check leaves no marker (review change 4)
run extend "$DATA/extend.json" bash -c "$PY scripts/shop02_checks.py extend $RUNS/shop02_s1 $RUNS/shop02_s2 $RUNS/shop02_s3 > $DATA/extend.json.tmp && mv $DATA/extend.json.tmp $DATA/extend.json && cat $DATA/extend.json"
for k in 1 2 3; do
  # plain greedy rows; reevaluate and scripted_shop rewrite or read data/jackdaw_42404f6/*.csv: one at a time
  run "plain_s$k" "$RUNS/shop02_s${k}_plain.done" $PY scripts/reevaluate.py --agents "shop02_s$k" --workers 1 --worker-threads 1 --note "$ENTRY, shop02 (PPO on the shop head, trunk frozen)"
  [ -n "${DRY:-}" ] || touch "$RUNS/shop02_s${k}_plain.done"
  run "panel_s$k" "$RUNS/shop02_s${k}_panel.done" $PY scripts/scripted_shop.py --run shop02 --models "shop02_s$k" --arms A \
      --chunks $WORKERS --workers $WORKERS --worker-threads 1 --entry "$ENTRY" --out "$RUNS/shop02_s${k}_panel"
  [ -n "${DRY:-}" ] || touch "$RUNS/shop02_s${k}_panel.done"
  run "derive_s$k" "$RUNS/shop02c_s$k/final.zip" $PY scripts/derive_sell_rule.py "$RUNS/shop02_s$k/final.zip" "$RUNS/shop02c_s$k/final.zip" --rule mass
  run "derive3_s$k" "$RUNS/shop02c3_s$k/final.zip" $PY scripts/derive_sell_rule.py "$RUNS/shop02_s$k/final.zip" "$RUNS/shop02c3_s$k/final.zip" --rule ln3
  run "plainc_s$k" "$RUNS/shop02c_s${k}_plain.done" $PY scripts/reevaluate.py --agents "shop02c_s$k" "shop02c3_s$k" --workers 2 --worker-threads 1 --note "$ENTRY, shop02 with shop01c's sell rule (secondary)"
  [ -n "${DRY:-}" ] || touch "$RUNS/shop02c_s${k}_plain.done"
done
run primary "$DATA/primary.txt" $PY logs/shop01c_primary.py --arm shop02 --base shop01b --out "$DATA/primary.txt"
run vsC "$DATA/vs_C.txt" $PY logs/shop01_primary.py --run shop02 --out "$DATA/vs_C.txt"
run readouts "$DATA/readouts.txt" $PY logs/shop02/readouts.py --out "$DATA/readouts.txt"
say "1M pipeline finished: primary in $DATA/primary.txt"
if [ -n "${DRY:-}" ] || grep -q '"extend": true' "$DATA/extend.json"; then
  for k in 1 2 3; do
    train "$k" "shop02_s${k}_2M" "$RUNS/shop02_s$k/final.zip" 2000000 "$RUNS/shop02_s$k,$RUNS/shop02_s${k}_2M" 1250000 1500000 1750000
    [ -n "${DRY:-}" ] || check "trunk_s${k}_2M" $PY scripts/shop02_checks.py trunk "$RUNS/shop01b_s$k/final.zip" "$RUNS/shop02_s${k}_2M/final.zip" || exit 0
    run "plain2M_s$k" "$RUNS/shop02_s${k}_2M_plain.done" $PY scripts/reevaluate.py --agents "shop02_s$k@2M" --workers 1 --worker-threads 1 --note "$ENTRY, shop02 extension to 2M"
    [ -n "${DRY:-}" ] || touch "$RUNS/shop02_s${k}_2M_plain.done"
  done
  run primary2M "$DATA/primary_2M.txt" $PY logs/shop01c_primary.py --arm shop02 --suffix @2M --base shop01b --out "$DATA/primary_2M.txt"
  say "2M extension finished"
else
  say "extension rule: no extension ($(cat "$DATA/extend.json"))"
fi
