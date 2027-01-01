#!/bin/bash
# Longer horizon: gamma 0.995 (prereg.md beside this file). From the job copy: bash notes/decisions/v3/long_horizon/launch.sh smoke|run
# After a crash: launch.sh resume SEED..., then launch.sh run. Recovery files are written every 1M steps; a copy that crashed before its
# first one has nothing to lose: move its run folder aside by hand, then launch.sh run.
# `run` is resumable by unit: a finished training run (final.zip) or evaluation (summary.json) is skipped; a run folder
# without final.zip stops the script, so a crash is looked at and never overwritten. A file STOPPED in it marks a copy
# stopped by rule; its seed is then skipped in training and its newest checkpoint is scored on its own.
set -u -o pipefail
MODE=${1:?smoke, run or resume}
HOME_DIR=/Users/garfield007/personal_projects/balatro_rl
PY=$HOME_DIR/.venvs/py-j130-fast/bin/python
RUNS=runs/jackdaw_1.3.0
HERE=notes/decisions/v3/long_horizon
A=$HOME_DIR/archive
RUN=v3_gamma995
OUT=${OUT:-..}                         # logs/, eval/ and launch_log.tsv live beside the code copy
export PYTHONPATH=native/python BALATRO_METAL_NA=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0 \
       BALATRO_METAL_FAST_TANH=0 BALATRO_AMX_FAST_TANH=0
mkdir -p "$OUT/logs" "$OUT/eval"
log() { printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$1" "$2" "$(git rev-parse --short=8 HEAD)" \
  "$(pmset -g batt | head -1 | sed "s/.*'\(.*\)'.*/\1/")" "$(df -g . | awk 'NR==2{print $4}')GiB" | tee -a "$OUT/launch_log.tsv"; }
die() { log stop "$1"; exit 1; }

[ -z "$(git status --porcelain)" ] || die "the job copy is not clean"
git diff --quiet f13b73ab HEAD -- scripts native || die "scripts/ or native/ differ from f13b73ab"
shasum -a 256 native/python/balatro_native/_native.abi3.so | grep -q ^e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592 \
  || die "the engine module is not the pinned one"

train() {  # seed, last step, run name, gamma [, checkpoint to resume, log name]: the recipe of v3_anneal_200m
  local k=$1 steps=$2 name=$3 gamma=$4 ckpt=${5:-} log=${6:-$3}
  $PY scripts/train_ppo_baseline.py \
    --policy v3 --obs-version v3 --reward v3 --actions 2304 --honest-menu --discard-menu --discard-draws 6 \
    --shop-actions --shop-visit-cap 30 --native --native-threads 3 --torch-threads 2 --device cpu --seed-in-prefix \
    --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --max-steps 1000 --gamma "$gamma" --gae-lambda 0.95 --norm-reward \
    --lr 3e-4 --lr-schedule linear --lr-final 3e-5 --schedule-steps 200000000 \
    --ent-coef 0.03 --ent-schedule linear --ent-final 0.005 --ent-schedule-steps 100000000 \
    --joker-moves --jmove-anchor --tarot-steps --hand-moves --hmove-anchor --jm-substep-gamma 0.997 --jm-substep-lambda 0.95 \
    --slot-act silu --slot-center --move-phase-bias --compact-actor --trunk-width 128 --head-width 64 \
    --move-prior-coef 0.04 --move-prior-mode floor --jm-prior 0.01 --hm-prior 0.005 \
    --sell-prior-coef 0.04 --sell-prior 0.02 --sell-prior-schedule linear --sell-prior-final 0.0 --sell-prior-schedule-steps 30000000 \
    --timesteps "$steps" --keep-ckpt 2 --keep-ckpt-every 50000000 --keep-ckpt-at 100000000 150000000 --ckpt-updates 122 \
    --log-interval 10 --seed "$k" --run-name "$name" ${ckpt:+--resume "$ckpt"} > "$OUT/logs/$log.log" 2>&1
}

batch() {  # last step, name prefix, gamma, seeds...
  local steps=$1 pre=$2 gamma=$3 k p pids=() bad=0; shift 3
  for k in "$@"; do
    [ ! -d "$RUNS/${pre}_s$k" ] || [ -f "$RUNS/${pre}_s$k/final.zip" ] || [ -f "$RUNS/${pre}_s$k/STOPPED" ] || die "${pre}_s$k has no final.zip: look before restarting"
  done
  for k in "$@"; do
    if [ -f "$RUNS/${pre}_s$k/final.zip" ] || [ -f "$RUNS/${pre}_s$k/STOPPED" ]; then echo "${pre}_s$k: done"; continue; fi
    log start "train:${pre}_s$k"; train "$k" "$steps" "${pre}_s$k" "$gamma" & pids+=($!)
  done
  for p in ${pids[@]+"${pids[@]}"}; do wait "$p" || bad=1; done
  log end "train:$pre seeds $* failed=$bad"; [ $bad = 0 ] || exit 1
}

newest() { local z n; for z in "$1"/ckpt/ppo_*_steps.zip; do n=${z##*/ppo_}; echo "${n%_steps.zip} $z"; done | sort -n | tail -1 | cut -d' ' -f2; }

resume() {  # last step, name prefix, seeds...: from each copy's newest checkpoint
  local steps=$1 pre=$2 k p n name ckpt pids=() bad=0; shift 2
  for k in "$@"; do
    name=${pre}_s$k
    [ ! -f "$RUNS/$name/final.zip" ] && [ ! -f "$RUNS/$name/STOPPED" ] || die "$name is finished or stopped"
    ckpt=$(newest "$RUNS/$name")
    [ -f "$ckpt" ] && [ -f "${ckpt%.zip}.resume.pkl" ] || die "$name has no complete checkpoint"
    n=1; while [ -f "$OUT/logs/$name.resume$n.log" ]; do n=$((n + 1)); done
    log resume "train:$name from $(basename "$ckpt")"; train "$k" "$steps" "$name" 0.995 "$ckpt" "$name.resume$n" & pids+=($!)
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

score() {  # panel name, seeds...: V3_DEV once per copy, every copy counted once
  local panel=$1 k z want got alive=(); shift
  for k in "$@"; do [ -f "$RUNS/${RUN}_s$k/STOPPED" ] || alive+=("$k"); done
  if [ ${#alive[@]} -gt 0 ]; then
    evaluate V3_DEV 1000 "$OUT/eval/$panel" $(for k in "${alive[@]}"; do echo "$RUNS/${RUN}_s$k/final.zip"; done)
    $PY scripts/panel_valid.py "$OUT/eval/$panel" --run $RUN --seeds "${alive[@]}" || die "panel:$panel INVALID"
  fi
  for k in "$@"; do  # a stopped copy: its newest checkpoint, if the run's own ledger names it; every panel rule but "is final.zip"
    [ -f "$RUNS/${RUN}_s$k/STOPPED" ] || continue
    z=$(newest "$PWD/$RUNS/${RUN}_s$k")                # v3_eval records the absolute path
    grep "$(shasum -a 256 "$z" | cut -d' ' -f1)" "$RUNS/${RUN}_s$k/artifacts.jsonl" | grep -q "$(basename "$z")" || die "$z is not in its ledger"
    evaluate V3_DEV 1000 "$OUT/eval/${RUN}_s${k}_stopped" "$z"
    want="FAIL ${RUN}_s$k: model $z is not ${RUN}_s$k/final.zip"
    got=$($PY scripts/panel_valid.py "$OUT/eval/${RUN}_s${k}_stopped" --run $RUN --seeds "$k" | grep ^FAIL)
    [ "$got" = "$want" ] || die "panel:${RUN}_s${k}_stopped INVALID: $got"
  done
}

same() { $PY $HERE/check.py "$@" || die "check:$1 FAILED"; }
P=$A/v3_anneal_200m
case $MODE in
  smoke) # Control: the parent recipe at its own gamma and seed prints the parent's first million steps again; beside it the real job, short,
         # with a seed no copy of this test uses. Then today's code must score the archived parents as it did on 29 Dec.
         batch 1000000 control_g99 0.99 7 & one=$!
         batch 1000000 smoke_g995 0.995 99 & two=$!
         wait $one || exit 1; wait $two || exit 1
         same log "$OUT/logs/control_g99_s7.log" "$P/logs/v3_anneal_200m_s7.log"
         same manifest "$RUNS/smoke_g995_s99" "$P/models/v3_anneal_200m_s7"
         evaluate V3_SMOKE 20 "$OUT/eval/smoke" "$RUNS/smoke_g995_s99/final.zip"
         evaluate V3_DEV 1000 "$OUT/eval/parents_again" "$P"/models/v3_anneal_200m_s{7,8,9}/final.zip
         same wins "$OUT/eval/parents_again" 441 392 464 ;;
  run)   batch 200000000 $RUN 0.995 19 20 21
         batch 200000000 $RUN 0.995 22 23 24
         for k in 19 20 21 22 23 24; do same manifest "$RUNS/${RUN}_s$k" "$P/models/v3_anneal_200m_s7"; done
         score ${RUN}_s19-21_dev 19 20 21
         score ${RUN}_s22-24_dev 22 23 24 ;;
  resume) shift; resume "${STEPS:-200000000}" "${PRE:-$RUN}" "$@" ;;
  *) echo "smoke, run or resume"; exit 2 ;;
esac
