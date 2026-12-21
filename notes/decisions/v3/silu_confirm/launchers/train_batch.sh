#!/bin/bash
# Train one batch of the SiLU confirmation night (prereg: notes/decisions/v3/silu_confirm/prereg.md). STAGED: run only
# after the owner approves the night's launches. Copy of act_jm_sweep/launchers/train_batch.sh with seeds, steps and
# the stop time taken from batches.tsv and the prereg.
# usage: train_batch.sh BATCH [smoke]   BATCH = a name in batches.tsv (column 2)
#   full: the batch's seeds and steps, run names v3_silucf_<ARM>_s<K>; smoke: first seed, 16,384 steps
# Every copy gets --stop-at: 09:50 SGT for every batch (owner window through 10:00 SGT), and launch + 20 min for canary.
# Exit: 0 = all copies wrote final.zip; 3 = a copy stopped at --stop-at without final.zip; 1 = crash or guard stop.
set -u
B=$1; MODE=${2:-full}
J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_silu_confirm
ROW=$(awk -F'\t' -v b="$B" '$2==b' "$J/batches.tsv")
[ -n "$ROW" ] || { echo "unknown batch $B"; exit 2; }
ARM=$(echo "$ROW" | cut -f3); SEEDS=$(echo "$ROW" | cut -f4); STEPS=$(echo "$ROW" | cut -f5); EXTRA=$(echo "$ROW" | cut -f6)
cd "$J/run" || exit 1
PY=".venvs/py-j130-fast/bin/python"
export PYTHONPATH="$J/run/native/python"
# Run B's stack, as in the screen (both arms; SiLU itself uses exact exp, the trunk's tanh uses the fast one).
# FAST_SILU is off by default; even if overridden via SILU_FAST_OPT=1, gate it to --slot-act silu batches only.
FAST_SILU_FLAG=0
case "$EXTRA" in *--slot-act\ silu*) FAST_SILU_FLAG=${SILU_FAST_OPT:-0} ;; esac
export BALATRO_MPS_HYBRID=1 BALATRO_AMX_ACTOR=1 BALATRO_METAL_TRAIN=1 BALATRO_PINGPONG=1 BALATRO_AMX_THREADS=2 \
  BALATRO_GPU_FLOCK=1 BALATRO_METAL_NA=1 BALATRO_METAL_FAST_TANH=1 BALATRO_AMX_FAST_TANH=1 \
  BALATRO_METAL_FAST_SILU=$FAST_SILU_FLAG BALATRO_AMX_FAST_SILU=$FAST_SILU_FLAG
if [ "$MODE" = smoke ]; then RUN="smoke_silucf_$ARM"; STEPS=16384; SEEDS=${SEEDS%% *}; else RUN="v3_silucf_$ARM"; fi
L="logs/$B"; mkdir -p "$L"; rm -f "$L/guard.STOPPED"
WINDOW_END=$(TZ=Asia/Singapore date -j -f "%Y-%m-%d %H:%M:%S" "$(TZ=Asia/Singapore date -v+2H +%Y-%m-%d) 09:50:00" +%s)
STOP_EPOCH=$WINDOW_END
case "$B" in canary_*) c=$(( $(date +%s) + 20 * 60 )); [ "$c" -lt "$STOP_EPOCH" ] && STOP_EPOCH=$c ;; esac
STOPARG="--stop-at $(date -r "$STOP_EPOCH" +%H:%M)"
BATT=$(pmset -g batt | tr '\n' ' ')
echo "$(date -u +%FT%TZ) LAUNCH $RUN seeds=[$SEEDS] steps=$STEPS extra=[$EXTRA] stop=[$STOPARG] head=$(git rev-parse --short HEAD) PYTHONPATH=$PYTHONPATH env=$(env | grep '^BALATRO_' | sort | tr '\n' ' ') pmset: $BATT" | tee -a logs/supervisor.log
recipe_args() {
  local K=$1
  printf '%s\n' --policy v3 --obs-version v3 --reward v3 --native \
    --discard-menu --shop-actions --actions 2304 \
    --max-steps 1000 --shop-visit-cap 30 \
    --timesteps "$STEPS" --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 \
    --lr 0.0003 --lr-schedule linear --lr-final 3e-05 \
    --ent-coef 0.03 --ent-schedule linear --ent-final 0.005 \
    --schedule-steps 100000000 --gamma 0.99 --gae-lambda 0.95 --norm-reward \
    --seed-in-prefix --torch-threads 2 --native-threads 3 --log-interval 10 \
    --keep-ckpt 2 --keep-ckpt-at 30000000 60000000 \
    $EXTRA $STOPARG \
    --seed "$K" --run-name "${RUN}_s$K"
}
pids=""
for K in $SEEDS; do
  caffeinate -i $PY scripts/train_ppo_baseline.py $(recipe_args "$K") > "$L/${RUN}_s$K.log" 2>&1 &
  pids="$pids $!"
  sleep 0.4
done
echo "$(date -u +%FT%TZ) PIDs:$pids" | tee -a logs/supervisor.log
gp=""
if [ "$MODE" != smoke ]; then
  bash "$J/guard.sh" "$B" "$RUN" "$SEEDS" > "$L/guard.out" 2>&1 &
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
