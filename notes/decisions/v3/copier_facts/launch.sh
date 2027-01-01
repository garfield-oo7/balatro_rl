#!/bin/bash
# Copier facts (prereg.md beside this file). Run from the job copy: bash notes/decisions/v3/copier_facts/launch.sh control|smoke|run
# After a crash: launch.sh resume SEED..., then launch.sh run. Recovery files are written every 1M steps; a copy that crashed before its
# first one has nothing to lose: move its run folder aside by hand, then launch.sh run.
# Each copy: its archived 200M checkpoint is rewritten with the three zero tables (v3_cf200_sK), then forked into a new run
# folder (v3_cf250_sK), exactly as the low-rate tail forked it. The archive is only read.
# `run` is resumable by unit: a finished training run (final.zip) or evaluation (summary.json) is skipped; a run folder
# without final.zip stops the script, so a crash is looked at and never overwritten. A file STOPPED in it marks a copy
# stopped by rule; its seed is then skipped in training and its newest checkpoint is scored on its own.
set -u -o pipefail
MODE=${1:?control, smoke, run or resume}
HOME_DIR=/Users/garfield007/personal_projects/balatro_rl
PY=$HOME_DIR/.venvs/py-j130-fast/bin/python
RUNS=runs/jackdaw_1.3.0
HERE=notes/decisions/v3/copier_facts
A=$HOME_DIR/archive
OUT=${OUT:-..}                         # logs/, eval/ and launch_log.tsv live beside the code copy
export PYTHONPATH=native/python BALATRO_METAL_NA=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0 \
       BALATRO_METAL_FAST_TANH=0 BALATRO_AMX_FAST_TANH=0
mkdir -p "$OUT/logs" "$OUT/eval"
log() { printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$1" "$2" "$(git rev-parse --short=8 HEAD)" \
  "$(pmset -g batt | head -1 | sed "s/.*'\(.*\)'.*/\1/")" "$(df -g . | awk 'NR==2{print $4}')GiB" | tee -a "$OUT/launch_log.tsv"; }
die() { log stop "$1"; exit 1; }

[ -z "$(git status --porcelain)" ] || die "the job copy is not clean"
shasum -a 256 native/python/balatro_native/_native.abi3.so | grep -q ^e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592 \
  || die "the engine module is not the pinned one"

parent() { if [ "$1" -le 3 ]; then echo "$A/v3_synergy_compact/models/v3_synergy_compact_s$1"; else echo "$A/v3_anneal_200m/models/v3_anneal_200m_s$1"; fi; }

convert() {  # seeds...: v3_cf200_sK, and the proof that it plays as its parent
  local k pids=() bad=0 p
  for k in "$@"; do
    [ -d "$RUNS/v3_cf200_s$k" ] || $PY scripts/v3_add_copier_facts.py "$(ls "$(parent "$k")"/ckpt/ppo_200*_steps.zip)" "$RUNS/v3_cf200_s$k" || die "convert s$k FAILED"
  done
  for k in "$@"; do
    OMP_NUM_THREADS=2 $PY $HERE/step_zero.py "$(parent "$k")" "$RUNS/v3_cf200_s$k" 20 > "$OUT/logs/step_zero_s$k.log" 2>&1 & pids+=($!)
  done
  for p in "${pids[@]}"; do wait "$p" || bad=1; done
  [ $bad = 0 ] || die "step_zero FAILED"
}

train() {  # seed, last step, run name, checkpoint to fork, 1 for copier facts [, checkpoint to resume, log name]
  local k=$1 steps=$2 name=$3 fork=$4 facts=$5 resume=${6:-} log=${7:-$3} extra=()
  [ "$k" -le 3 ] || extra=(--trunk-width 128 --head-width 64 --sell-prior-coef 0.04 --sell-prior 0.02 --sell-prior-schedule linear
                           --sell-prior-final 0.0 --sell-prior-schedule-steps 30000000)   # this floor reached 0 at 30M steps
  [ "$facts" = 0 ] || extra+=(--copier-facts)
  if [ -n "$resume" ]; then extra+=(--resume "$resume"); else extra+=(--fork-from "$fork"); fi
  $PY scripts/train_ppo_baseline.py \
    --policy v3 --obs-version v3 --reward v3 --actions 2304 --honest-menu --discard-menu --discard-draws 6 \
    --shop-actions --shop-visit-cap 30 --native --native-threads 3 --torch-threads 2 --device cpu --seed-in-prefix \
    --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --max-steps 1000 --gamma 0.99 --gae-lambda 0.95 --norm-reward \
    --lr 3e-4 --lr-schedule linear --lr-final 3e-5 --schedule-steps 200000000 \
    --ent-coef 0.03 --ent-schedule linear --ent-final 0.005 --ent-schedule-steps 100000000 \
    --joker-moves --jmove-anchor --tarot-steps --hand-moves --hmove-anchor --jm-substep-gamma 0.997 --jm-substep-lambda 0.95 \
    --slot-act silu --slot-center --move-phase-bias --compact-actor \
    --move-prior-coef 0.04 --move-prior-mode floor --jm-prior 0.01 --hm-prior 0.005 "${extra[@]}" \
    --timesteps "$steps" --keep-ckpt 2 --keep-ckpt-every 50000000 --ckpt-updates 122 --seed "$k" --run-name "$name" \
    > "$OUT/logs/$log.log" 2>&1
}

batch() {  # last step, name prefix, 1 for copier facts, seeds...
  local steps=$1 pre=$2 facts=$3 k p src pids=() bad=0; shift 3
  for k in "$@"; do
    [ ! -d "$RUNS/${pre}_s$k" ] || [ -f "$RUNS/${pre}_s$k/final.zip" ] || [ -f "$RUNS/${pre}_s$k/STOPPED" ] || die "${pre}_s$k has no final.zip: look before restarting"
  done
  for k in "$@"; do
    if [ -f "$RUNS/${pre}_s$k/final.zip" ] || [ -f "$RUNS/${pre}_s$k/STOPPED" ]; then echo "${pre}_s$k: done"; continue; fi
    if [ "$facts" = 1 ]; then src=$RUNS/v3_cf200_s$k; else src=$(parent "$k"); fi
    log start "train:${pre}_s$k"; train "$k" "$steps" "${pre}_s$k" "$(ls "$src"/ckpt/ppo_200*_steps.zip)" "$facts" & pids+=($!)
  done
  for p in ${pids[@]+"${pids[@]}"}; do wait "$p" || bad=1; done
  log end "train:$pre seeds $* failed=$bad"; [ $bad = 0 ] || exit 1
}

resume() {  # last step, name prefix, seeds...: from each copy's newest checkpoint of its own
  local steps=$1 pre=$2 k p n name ckpt pids=() bad=0; shift 2
  for k in "$@"; do
    name=${pre}_s$k
    [ ! -f "$RUNS/$name/final.zip" ] && [ ! -f "$RUNS/$name/STOPPED" ] || die "$name is finished or stopped"
    ckpt=$(newest "$RUNS/$name")
    [ -f "$ckpt" ] && [ -f "${ckpt%.zip}.resume.pkl" ] || die "$name has no complete checkpoint"
    n=1; while [ -f "$OUT/logs/$name.resume$n.log" ]; do n=$((n + 1)); done
    log resume "train:$name from $(basename "$ckpt")"; train "$k" "$steps" "$name" "" 1 "$ckpt" "$name.resume$n" & pids+=($!)
  done
  for p in "${pids[@]}"; do wait "$p" || bad=1; done
  log end "resume:$pre seeds $* failed=$bad"; [ $bad = 0 ] || exit 1
}

evaluate() {  # block, n, out, models...
  local block=$1 n=$2 out=$3; shift 3
  if [ -f "$out/summary.json" ]; then echo "$out: played"
  else
    log start "eval:$(basename "$out")"
    $PY scripts/v3_eval.py --models "$@" --block "$block" --n "$n" --out "$out" --workers 10 --chunks 4 --batch-size 8 \
      --fast-amx --offer-log > "$OUT/logs/$(basename "$out").log" 2>&1 || die "eval:$(basename "$out") FAILED"
  fi
  $PY scripts/ao_check.py "$out" >> "$OUT/logs/$(basename "$out").log" 2>&1 || die "eval:$(basename "$out") AO_CHECK_FAILED"
  log end "eval:$(basename "$out")"
}

newest() { local z n; for z in "$1"/ckpt/ppo_*_steps.zip; do n=${z##*/ppo_}; echo "${n%_steps.zip} $z"; done | sort -n | tail -1 | cut -d' ' -f2; }

score() {  # panel name, seeds...: V3_DEV once per copy, every copy counted once
  local panel=$1 k z want got alive=(); shift
  for k in "$@"; do [ -f "$RUNS/v3_cf250_s$k/STOPPED" ] || alive+=("$k"); done
  if [ ${#alive[@]} -gt 0 ]; then
    evaluate V3_DEV 1000 "$OUT/eval/$panel" $(for k in "${alive[@]}"; do echo "$RUNS/v3_cf250_s$k/final.zip"; done)
    $PY scripts/panel_valid.py "$OUT/eval/$panel" --run v3_cf250 --seeds "${alive[@]}" || die "panel:$panel INVALID"
  fi
  for k in "$@"; do  # a stopped copy: its newest checkpoint, if the run's own ledger names it; every panel rule but "is final.zip"
    [ -f "$RUNS/v3_cf250_s$k/STOPPED" ] || continue
    z=$(newest "$PWD/$RUNS/v3_cf250_s$k")               # v3_eval records the absolute path
    grep "$(shasum -a 256 "$z" | cut -d' ' -f1)" "$RUNS/v3_cf250_s$k/artifacts.jsonl" | grep -q "$(basename "$z")" || die "$z is not in its ledger"
    evaluate V3_DEV 1000 "$OUT/eval/v3_cf250_s${k}_stopped" "$z"
    want="FAIL v3_cf250_s$k: model $z is not v3_cf250_s$k/final.zip"
    got=$($PY scripts/panel_valid.py "$OUT/eval/v3_cf250_s${k}_stopped" --run v3_cf250 --seeds "$k" | grep ^FAIL)
    [ "$got" = "$want" ] || die "panel:v3_cf250_s${k}_stopped INVALID: $got"
  done
}
case $MODE in
  control) # Facts off: the tail's own forks must print the tail's own first million steps again.
         batch 201000000 control_tail 0 1 7
         for k in 1 7; do $PY notes/decisions/v3/half_lr/check.py log "$OUT/logs/control_tail_s$k.log" "$A/v3_low_rate_tail/logs/v3_tail250_s$k.log" || die "control s$k differs"; done ;;
  smoke) # The real job, short.
         convert 1 7
         batch 201000000 smoke_cf 1 1 7
         evaluate V3_SMOKE 20 "$OUT/eval/smoke" "$RUNS"/smoke_cf_s{1,7}/final.zip ;;
  run)   convert 1 2 3 7 8 9
         batch 250000000 v3_cf250 1 1 2 3
         batch 250000000 v3_cf250 1 7 8 9
         score v3_cf250_s1-3_dev 1 2 3
         score v3_cf250_s7-9_dev 7 8 9 ;;
  resume) shift; resume "${STEPS:-250000000}" "${PRE:-v3_cf250}" "$@" ;;
  *) echo "control, smoke, run or resume"; exit 2 ;;
esac
