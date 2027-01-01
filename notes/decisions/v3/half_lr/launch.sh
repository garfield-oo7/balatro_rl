#!/bin/bash
# Half the starting learning rate (prereg.md beside this file). From the job copy: bash notes/decisions/v3/half_lr/launch.sh smoke|run
# After a crash: launch.sh resume compact|anneal SEED..., then launch.sh run.
# `run` is resumable by unit: a finished training run (final.zip) or evaluation (summary.json) is skipped; a run folder
# without final.zip stops the script, so a crash is looked at and never overwritten. A file STOPPED in it marks a copy
# stopped by rule; its seed is then skipped and scored by hand (prereg.md, "Stop rules").
set -u -o pipefail
MODE=${1:?smoke, run or resume}
HOME_DIR=/Users/garfield007/personal_projects/balatro_rl
PY=$HOME_DIR/.venvs/py-j130-fast/bin/python
RUNS=runs/jackdaw_1.3.0
HERE=notes/decisions/v3/half_lr
OUT=${OUT:-..}                         # logs/, eval/ and launch_log.tsv live beside the code copy
export PYTHONPATH=native/python BALATRO_METAL_NA=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0 \
       BALATRO_METAL_FAST_TANH=0 BALATRO_AMX_FAST_TANH=0
mkdir -p "$OUT/logs" "$OUT/eval"

log() { printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$1" "$2" "$(git rev-parse --short=8 HEAD)" \
  "$(pmset -g batt | head -1 | sed "s/.*'\(.*\)'.*/\1/")" "$(df -g . | awk 'NR==2{print $4}')GiB" | tee -a "$OUT/launch_log.tsv"; }
die() { log stop "$1"; exit 1; }

[ -z "$(git status --porcelain)" ] || die "the job copy is not clean"
# The champion replay of 1 Jan 2027 (481/429/434) proved the scoring route at 8d1d9a21; this run must use the same code.
git diff --quiet 8d1d9a21 HEAD -- scripts native || die "scripts/ or native/ differ from 8d1d9a21"
shasum -a 256 native/python/balatro_native/_native.abi3.so | grep -q ^e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592 \
  || die "the engine module is not the pinned one"

train() {  # recipe (compact or anneal), seed, last step, run name, starting learning rate [, checkpoint to resume, log name]
  local recipe=$1 k=$2 steps=$3 name=$4 lr=$5 ckpt=${6:-} log=${7:-$4} sell=()
  [ "$recipe" = compact ] || sell=(--sell-prior-coef 0.04 --sell-prior 0.02 --sell-prior-schedule linear
                                   --sell-prior-final 0.0 --sell-prior-schedule-steps 30000000)
  $PY scripts/train_ppo_baseline.py \
    --policy v3 --obs-version v3 --reward v3 --actions 2304 --honest-menu --discard-menu --discard-draws 6 \
    --shop-actions --shop-visit-cap 30 --native --native-threads 3 --torch-threads 2 --device cpu --seed-in-prefix \
    --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --max-steps 1000 --gamma 0.99 --gae-lambda 0.95 --norm-reward \
    --lr "$lr" --lr-schedule linear --lr-final 3e-5 --schedule-steps 200000000 \
    --ent-coef 0.03 --ent-schedule linear --ent-final 0.005 --ent-schedule-steps 100000000 \
    --joker-moves --jmove-anchor --tarot-steps --hand-moves --hmove-anchor --jm-substep-gamma 0.997 --jm-substep-lambda 0.95 \
    --slot-act silu --slot-center --move-phase-bias --compact-actor --trunk-width 128 --head-width 64 \
    --move-prior-coef 0.04 --move-prior-mode floor --jm-prior 0.01 --hm-prior 0.005 ${sell[@]+"${sell[@]}"} \
    --timesteps "$steps" --keep-ckpt 2 --keep-ckpt-every 50000000 --keep-ckpt-at 100000000 150000000 --log-interval 10 \
    --seed "$k" --run-name "$name" ${ckpt:+--resume "$ckpt"} > "$OUT/logs/$log.log" 2>&1
}

batch() {  # recipe, last step, name prefix, starting learning rate, seeds...
  local recipe=$1 steps=$2 pre=$3 lr=$4 k p pids=() bad=0; shift 4
  for k in "$@"; do
    [ -f "$RUNS/${pre}_s$k/STOPPED" ] || [ ! -d "$RUNS/${pre}_s$k" ] || [ -f "$RUNS/${pre}_s$k/final.zip" ] || die "${pre}_s$k has no final.zip: look before restarting"
  done
  for k in "$@"; do
    if [ -f "$RUNS/${pre}_s$k/final.zip" ] || [ -f "$RUNS/${pre}_s$k/STOPPED" ]; then echo "${pre}_s$k: done"; continue; fi
    log start "train:${pre}_s$k"; train "$recipe" "$k" "$steps" "${pre}_s$k" "$lr" & pids+=($!)
  done
  for p in ${pids[@]+"${pids[@]}"}; do wait "$p" || bad=1; done
  log end "train:$pre seeds $* failed=$bad"; [ $bad = 0 ] || exit 1
}

resume() {  # recipe, last step, name prefix, starting learning rate, seeds...: from each copy's newest checkpoint
  local recipe=$1 steps=$2 pre=$3 lr=$4 k p n name ckpt pids=() bad=0; shift 4
  for k in "$@"; do
    name=${pre}_s$k
    [ ! -f "$RUNS/$name/final.zip" ] && [ ! -f "$RUNS/$name/STOPPED" ] || die "$name is finished or stopped"
    ckpt=$(ls "$RUNS/$name"/ckpt/ppo_*_steps.zip | sort -t_ -k"$(echo "$RUNS/$name/ckpt/ppo" | tr -cd _ | wc -c | awk '{print $1+2}')" -n | tail -1)
    [ -n "$ckpt" ] && [ -f "${ckpt%.zip}.resume.pkl" ] || die "$name has no complete checkpoint"
    n=1; while [ -f "$OUT/logs/$name.resume$n.log" ]; do n=$((n + 1)); done
    log resume "train:$name from $(basename "$ckpt")"; train "$recipe" "$k" "$steps" "$name" "$lr" "$ckpt" "$name.resume$n" & pids+=($!)
  done
  for p in ${pids[@]+"${pids[@]}"}; do wait "$p" || bad=1; done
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

f() { local pre=$1 k; shift; for k in "$@"; do [ -f "$RUNS/${pre}_s$k/STOPPED" ] || echo "$RUNS/${pre}_s$k/final.zip"; done; }
same() { $PY $HERE/check.py "$@" || die "check:$1 FAILED"; }
A=$HOME_DIR/archive
case $MODE in
  smoke) # Control: the parents' own recipe and seeds must print the parents' own first million steps again.
         batch compact 1000000 control_compact 3e-4 1
         batch anneal 1000000 control_anneal 3e-4 7
         same log "$OUT/logs/control_compact_s1.log" "$A/v3_synergy_compact/logs/v3_synergy_compact_s1.log"
         same log "$OUT/logs/control_anneal_s7.log" "$A/v3_anneal_200m/logs/v3_anneal_200m_s7.log"
         # The real job, short: a seed that no copy of this test uses.
         batch compact 1000000 smoke_halflr_compact 1.5e-4 99 & one=$!
         batch anneal 1000000 smoke_halflr_anneal 1.5e-4 99 & two=$!
         wait $one || exit 1; wait $two || exit 1
         same manifest "$RUNS/smoke_halflr_compact_s99" "$A/v3_synergy_compact/models/v3_synergy_compact_s1"
         same manifest "$RUNS/smoke_halflr_anneal_s99" "$A/v3_anneal_200m/models/v3_anneal_200m_s7"
         evaluate V3_SMOKE 20 "$OUT/eval/smoke" $(f smoke_halflr_compact 99) $(f smoke_halflr_anneal 99) ;;
  run)   batch compact 200000000 v3_halflr_compact 1.5e-4 13 14 15
         batch anneal 200000000 v3_halflr_anneal 1.5e-4 16 17 18
         for k in 13 14 15; do same manifest "$RUNS/v3_halflr_compact_s$k" "$A/v3_synergy_compact/models/v3_synergy_compact_s1"; done
         for k in 16 17 18; do same manifest "$RUNS/v3_halflr_anneal_s$k" "$A/v3_anneal_200m/models/v3_anneal_200m_s7"; done
         evaluate V3_DEV 1000 "$OUT/eval/v3_halflr_compact_dev" $(f v3_halflr_compact 13 14 15)
         evaluate V3_DEV 1000 "$OUT/eval/v3_halflr_anneal_dev" $(f v3_halflr_anneal 16 17 18)
         $PY scripts/panel_valid.py "$OUT/eval/v3_halflr_compact_dev" --run v3_halflr_compact --seeds 13 14 15 || die "panel:compact INVALID"
         $PY scripts/panel_valid.py "$OUT/eval/v3_halflr_anneal_dev" --run v3_halflr_anneal --seeds 16 17 18 || die "panel:anneal INVALID" ;;
  resume) recipe=$2; shift 2; resume "$recipe" "${STEPS:-200000000}" "${PRE:-v3_halflr_$recipe}" 1.5e-4 "$@" ;;
  *) echo "smoke, run or resume"; exit 2 ;;
esac
