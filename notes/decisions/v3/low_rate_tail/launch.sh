#!/bin/bash
# Low-rate tail (prereg.md beside this file). Run from the job copy: bash notes/decisions/v3/low_rate_tail/launch.sh smoke|run
# Each copy is a fork of its own archived 200M checkpoint into a new run folder. The archive is only read.
# `run` is resumable by unit: a finished training run (final.zip) or evaluation (summary.json) is skipped; a run folder
# without final.zip stops the script, so a crash is looked at and never overwritten.
set -u -o pipefail
MODE=${1:?smoke or run}
HOME_DIR=/Users/garfield007/personal_projects/balatro_rl
PY=$HOME_DIR/.venvs/py-j130-fast/bin/python
RUNS=runs/jackdaw_1.3.0
OUT=${OUT:-..}                         # logs/, eval/ and launch_log.tsv live beside the code copy
export PYTHONPATH=native/python BALATRO_METAL_NA=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0 \
       BALATRO_METAL_FAST_TANH=0 BALATRO_AMX_FAST_TANH=0
mkdir -p "$OUT/logs" "$OUT/eval"
[ -z "$(git status --porcelain)" ] || { echo "the job copy is not clean"; exit 1; }

log() { printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$1" "$2" "$(git rev-parse --short HEAD)" \
  "$(pmset -g batt | head -1 | sed "s/.*'\(.*\)'.*/\1/")" "$(df -g . | awk 'NR==2{print $4}')GiB" | tee -a "$OUT/launch_log.tsv"; }

train() {  # seed, last step, run name
  local k=$1 steps=$2 name=$3 parent ckpt sell=()
  if [ "$k" -le 3 ]; then parent=$HOME_DIR/archive/v3_synergy_compact/models/v3_synergy_compact_s$k
  else
    parent=$HOME_DIR/archive/v3_anneal_200m/models/v3_anneal_200m_s$k       # its sell floor reached 0 at 30M steps
    sell=(--trunk-width 128 --head-width 64 --sell-prior-coef 0.04 --sell-prior 0.02 --sell-prior-schedule linear
          --sell-prior-final 0.0 --sell-prior-schedule-steps 30000000)
  fi
  ckpt=$(ls "$parent"/ckpt/ppo_200*_steps.zip) || return 1
  $PY scripts/train_ppo_baseline.py --fork-from "$ckpt" \
    --policy v3 --obs-version v3 --reward v3 --actions 2304 --honest-menu --discard-menu --discard-draws 6 \
    --shop-actions --shop-visit-cap 30 --native --native-threads 3 --torch-threads 2 --device cpu --seed-in-prefix \
    --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --max-steps 1000 --gamma 0.99 --gae-lambda 0.95 --norm-reward \
    --lr 3e-4 --lr-schedule linear --lr-final 3e-5 --schedule-steps 200000000 \
    --ent-coef 0.03 --ent-schedule linear --ent-final 0.005 --ent-schedule-steps 100000000 \
    --joker-moves --jmove-anchor --tarot-steps --hand-moves --hmove-anchor --jm-substep-gamma 0.997 --jm-substep-lambda 0.95 \
    --slot-act silu --slot-center --move-phase-bias --compact-actor \
    --move-prior-coef 0.04 --move-prior-mode floor --jm-prior 0.01 --hm-prior 0.005 ${sell[@]+"${sell[@]}"} \
    --timesteps "$steps" --keep-ckpt 2 --keep-ckpt-every 50000000 --seed "$k" --run-name "$name" \
    > "$OUT/logs/$name.log" 2>&1
}

batch() {  # last step, name prefix, seeds...
  local steps=$1 pre=$2 k pids=() bad=0; shift 2
  for k in "$@"; do
    [ ! -d "$RUNS/${pre}_s$k" ] || [ -f "$RUNS/${pre}_s$k/final.zip" ] || { echo "$RUNS/${pre}_s$k has no final.zip: look before restarting"; exit 1; }
  done
  for k in "$@"; do
    if [ -f "$RUNS/${pre}_s$k/final.zip" ]; then echo "${pre}_s$k: done"; continue; fi
    log start "train:${pre}_s$k"; train "$k" "$steps" "${pre}_s$k" & pids+=($!)
  done
  for p in ${pids[@]+"${pids[@]}"}; do wait "$p" || bad=1; done
  log end "train:$pre seeds $* failed=$bad"; [ $bad = 0 ] || exit 1
}

evaluate() {  # block, n, out, models...
  local block=$1 n=$2 out=$3; shift 3
  if [ -f "$out/summary.json" ]; then echo "$out: played"
  else
    log start "eval:$(basename "$out")"
    $PY scripts/v3_eval.py --models "$@" --block "$block" --n "$n" --out "$out" --workers 10 --chunks 4 --batch-size 8 \
      --fast-amx --offer-log > "$OUT/logs/$(basename "$out").log" 2>&1 || { log end "eval:FAILED"; exit 1; }
  fi
  $PY scripts/ao_check.py "$out" >> "$OUT/logs/$(basename "$out").log" 2>&1 || { log end "eval:AO_CHECK_FAILED"; exit 1; }
  log end "eval:$(basename "$out")"
}

f() { local pre=$1 k; shift; for k in "$@"; do echo "$RUNS/${pre}_s$k/final.zip"; done; }
case $MODE in
  smoke) batch 200400000 smoke_tail 1 7
         evaluate V3_SMOKE 20 "$OUT/eval/smoke" $(f smoke_tail 1 7) ;;
  run)   batch 250000000 v3_tail250 1 2 3
         batch 250000000 v3_tail250 7 8 9
         evaluate V3_DEV 1000 "$OUT/eval/v3_tail250_s1-3_dev" $(f v3_tail250 1 2 3)
         evaluate V3_DEV 1000 "$OUT/eval/v3_tail250_s7-9_dev" $(f v3_tail250 7 8 9)
         for k in 1 2 3 7 8 9; do tail -1 "$RUNS/v3_tail250_s$k/artifacts.jsonl"; done
         $PY scripts/panel_valid.py "$OUT/eval/v3_tail250_s1-3_dev" --seeds 1 2 3 || { log end "panel:s1-3 INVALID"; exit 1; }
         $PY scripts/panel_valid.py "$OUT/eval/v3_tail250_s7-9_dev" --seeds 7 8 9 || { log end "panel:s7-9 INVALID"; exit 1; } ;;
  champion_offers)                     # the archived champion replayed once with the offer log (prereg.md, "Offer log")
         a=$HOME_DIR/archive/v3_synergy_compact/models
         evaluate V3_DEV 1000 "$OUT/eval/champion_offers_dev" "$a"/v3_synergy_compact_s{1,2,3}/final.zip
         $PY scripts/panel_valid.py "$OUT/eval/champion_offers_dev" --seeds 1 2 3 || { log end "panel:offers INVALID"; exit 1; }
         $PY -c "import json,sys; w=[c['wins'] for c in json.load(open(sys.argv[1]))['copies'].values()]; print(w); sys.exit(w != [481, 429, 434])" \
           "$OUT/eval/champion_offers_dev/summary.json" || { log end "panel:offers OTHER_WINS"; exit 1; } ;;
  *) echo "smoke, run or champion_offers"; exit 2 ;;
esac
