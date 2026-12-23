#!/bin/bash
# Train one batch of v3_jm_silu_ent_fork50m (prereg: notes/decisions/v3/jm_silu_ent_fork50m/prereg.md).
# usage: train_batch.sh BATCH [full|smoke|resume]
# Exit: 0 = all copies wrote final.zip; 3 = a copy stopped without final.zip; 1 = crash or guard stop.
set -u
B=$1; MODE=${2:-full}
J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_ent_fork50m
ROW=$(awk -F'\t' -v b="$B" '$2==b' "$J/batches.tsv")
[ -n "$ROW" ] || { echo "unknown batch $B"; exit 2; }
ARM=$(echo "$ROW" | cut -f3); SEEDS=$(echo "$ROW" | cut -f4); STEPS=$(echo "$ROW" | cut -f5); EXTRA=$(echo "$ROW" | cut -f6)
cd "$J/run" || exit 1
PY=".venvs/py-j130-fast/bin/python"
export PYTHONPATH="$J/run/native/python"
# Run B Metal NA stack with exact SiLU (BALATRO_*_FAST_SILU=0), matching parent ent100_200m identically.
export BALATRO_MPS_HYBRID=1 BALATRO_AMX_ACTOR=1 BALATRO_METAL_TRAIN=1 BALATRO_PINGPONG=1 BALATRO_AMX_THREADS=2 \
  BALATRO_GPU_FLOCK=1 BALATRO_METAL_NA=1 BALATRO_METAL_FAST_TANH=1 BALATRO_AMX_FAST_TANH=1 \
  BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0

# Exact 8-digit 50M parent checkpoints (NEVER wildcard: s3 also had a 5M ppo_5000550 file in source dir).
parent_ckpt_for_seed() {
  case "$1" in
    1) echo "$J/parent_50m/v3_ent100_jm200_s1/ckpt/ppo_50001746_steps.zip" ;;
    2) echo "$J/parent_50m/v3_ent100_jm200_s2/ckpt/ppo_50007592_steps.zip" ;;
    3) echo "$J/parent_50m/v3_ent100_jm200_s3/ckpt/ppo_50001470_steps.zip" ;;
    *) return 1 ;;
  esac
}

latest_resume_ckpt() {
  local run_dir=$1
  $PY - "$run_dir" <<'PYEOF'
import json, re, sys
from pathlib import Path
rd = Path(sys.argv[1])
ledger = rd / "artifacts.jsonl"
best = None
if ledger.is_file():
    for line in ledger.read_text().splitlines():
        try: r = json.loads(line)
        except ValueError: continue
        rel = r.get("file", "")
        m = re.fullmatch(r"ckpt/ppo_(\d+)_steps\.zip", rel)
        if m and (rd / rel).is_file() and (rd / rel.replace(".zip", ".resume.pkl")).is_file():
            step = int(m.group(1))
            if best is None or step > best[0]:
                best = (step, str(rd / rel))
if best is None:
    raise SystemExit(1)
print(best[1])
PYEOF
}

if [ "$MODE" = smoke ]; then
  RUN="smoke_fork50m_$ARM"
  # s1 starts at 50,001,746 -> +16,384 steps (2 rollouts) with log-interval 1 so diag/* & sells_per_game print in smoke.
  STEPS=50018130
  LOG_INT=1
  LOG_EXT=".log"
  SEEDS=${SEEDS%% *}
elif [ "$MODE" = resume ]; then
  RUN="v3_fork50m_$ARM"
  LOG_INT=10
  LOG_EXT=".resume.log"
else
  RUN="v3_fork50m_$ARM"
  LOG_INT=10
  LOG_EXT=".log"
fi

L="logs/$B"; mkdir -p "$L"; rm -f "$L/guard.STOPPED"
if [ "$MODE" = resume ]; then
  if [ -s "$L/${RUN}_s1${LOG_EXT}" ]; then
    LOG_EXT=".resume.$(date -u +%Y%m%dT%H%M%SZ).log"
  fi
  for K in $SEEDS; do
    [ -d "runs/jackdaw_1.3.0/${RUN}_s$K" ] || { echo "missing run dir for resume: ${RUN}_s$K" >&2; exit 2; }
    if [ ! -f "runs/jackdaw_1.3.0/${RUN}_s$K/final.zip" ]; then
      latest_resume_ckpt "runs/jackdaw_1.3.0/${RUN}_s$K" >/dev/null || { echo "missing ledger-verified ckpt for ${RUN}_s$K" >&2; exit 2; }
    fi
  done
else
  for K in $SEEDS; do
    PC=$(parent_ckpt_for_seed "$K") || { echo "unknown seed $K" >&2; exit 2; }
    [ -f "$PC" ] || { echo "missing staged parent 50M checkpoint: $PC" >&2; exit 2; }
    if [ "$MODE" != smoke ]; then
      if [ -e "runs/jackdaw_1.3.0/${RUN}_s$K" ] || [ -s "$L/${RUN}_s$K.log" ]; then
        echo "REFUSING TO OVERWRITE EXISTING RUN OR LOG FOR ${RUN}_s$K (clean or resume explicitly)" >&2
        exit 4
      fi
    fi
  done
fi

BATT=$(pmset -g batt | tr '\n' ' ')
echo "$(date -u +%FT%TZ) LAUNCH mode=$MODE $RUN seeds=[$SEEDS] steps=$STEPS log_interval=$LOG_INT log_ext=$LOG_EXT extra=[$EXTRA] head=$(git rev-parse --short HEAD) PYTHONPATH=$PYTHONPATH env=$(env | grep '^BALATRO_' | sort | tr '\n' ' ') pmset: $BATT" | tee -a logs/supervisor.log

recipe_args() {
  local K=$1
  local START_FLAG START_PATH
  if [ "$MODE" = resume ]; then
    START_FLAG="--resume"
    START_PATH=$(latest_resume_ckpt "runs/jackdaw_1.3.0/${RUN}_s$K")
  else
    START_FLAG="--fork-from"
    START_PATH=$(parent_ckpt_for_seed "$K")
  fi
  printf '%s\n' --policy v3 --obs-version v3 --reward v3 --native \
    --discard-menu --shop-actions --actions 2304 \
    --max-steps 1000 --shop-visit-cap 30 \
    --timesteps "$STEPS" --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 \
    --lr 0.0003 --lr-schedule linear --lr-final 3e-05 \
    --gamma 0.99 --gae-lambda 0.95 --norm-reward \
    --seed-in-prefix --torch-threads 2 --native-threads 3 --log-interval "$LOG_INT" \
    --keep-ckpt 2 \
    "$START_FLAG" "$START_PATH" \
    $EXTRA \
    --seed "$K" --run-name "${RUN}_s$K"
}

pids=""
for K in $SEEDS; do
  if [ "$MODE" = resume ] && [ -f "runs/jackdaw_1.3.0/${RUN}_s$K/final.zip" ]; then
    echo "$(date -u +%FT%TZ) SKIP_RESUME ${RUN}_s$K (final.zip already exists)" | tee -a logs/supervisor.log
    continue
  fi
  caffeinate -i $PY scripts/train_ppo_baseline.py $(recipe_args "$K") > "$L/${RUN}_s$K${LOG_EXT}" 2>&1 &
  pids="$pids $!"
  sleep 0.4
done
echo "$(date -u +%FT%TZ) PIDs:$pids" | tee -a logs/supervisor.log
gp=""
if [ "$MODE" != smoke ] && [ -n "$pids" ]; then
  bash "$J/guard.sh" "$B" "$RUN" "$SEEDS" "$LOG_EXT" > "$L/guard.out" 2>&1 &
  gp=$!
  echo "$(date -u +%FT%TZ) Guard PID: $gp" | tee -a logs/supervisor.log
fi
rcs=""; bad=0
for p in $pids; do rc=0; wait "$p" || rc=$?; rcs="$rcs $rc"; [ "$rc" -eq 0 ] || bad=1; done
echo "$(date -u +%FT%TZ) EXITS $RUN:$rcs" | tee -a logs/supervisor.log
[ -n "$gp" ] && kill "$gp" 2>/dev/null
[ -f "$L/guard.STOPPED" ] && exit 1
[ "$bad" -eq 0 ] || exit 1
for K in $SEEDS; do [ -f "runs/jackdaw_1.3.0/${RUN}_s$K/final.zip" ] || exit 3; done
exit 0
