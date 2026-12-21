#!/bin/bash
# Train one batch of the v3-act-jm-sweep (owner-approved Option B, night of 20-21 Dec 2026, through 13:30 SGT).
# usage: train_batch.sh BATCH [smoke]   BATCH = a name in batches.tsv (e.g. jm_tanh)
#   full: s1-s3, 100M steps each, run names v3_actjm_<BATCH>_s<K>; smoke: s1 only, 16,384 steps, smoke_actjm_<BATCH>
# Exit: 0 = all copies wrote final.zip; 3 = a copy exited 0 without final.zip (--stop-at); 1 = crash or guard stop.
set -u
B=$1; MODE=${2:-full}
J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_act_jm_sweep
EXTRA=$(awk -F'\t' -v b="$B" '$2==b{print $3}' "$J/batches.tsv")
[ -n "$EXTRA" ] || { echo "unknown batch $B"; exit 2; }
cd "$J/run" || exit 1
PY=".venvs/py-j130-fast/bin/python"
export PYTHONPATH="$J/run/native/python"
export BALATRO_MPS_HYBRID=1 BALATRO_AMX_ACTOR=1 BALATRO_METAL_TRAIN=1 BALATRO_PINGPONG=1 BALATRO_AMX_THREADS=2 \
  BALATRO_GPU_FLOCK=1 BALATRO_METAL_NA=1 BALATRO_METAL_FAST_TANH=1 BALATRO_AMX_FAST_TANH=1
if [ "$MODE" = smoke ]; then RUN="smoke_actjm_$B"; STEPS=16384; SEEDS="1"; else RUN="v3_actjm_$B"; STEPS=100000000; SEEDS="1 2 3"; fi
L="logs/$B"; mkdir -p "$L"; rm -f "$L/guard.STOPPED"
# owner amendment 21 Dec 03:04 SGT: no wall-clock cutoff for the No-AO batches.
# owner amendment 3 (21 Dec ~04:05 SGT): the JM batches run after the No-AO ones "till the deadline" (13:30 SGT), so a
# jm_* batch gets --stop-at = 13:20 SGT in the machine's local HH:MM (a copy stopped by it writes no final.zip).
STOPARG=""
case "$B" in jm_*)
  STOP_EPOCH=$(TZ=Asia/Singapore date -j -f "%Y-%m-%d %H:%M:%S" "2026-12-21 13:20:00" +%s)
  STOPARG="--stop-at $(date -r "$STOP_EPOCH" +%H:%M)" ;;
esac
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
  bash "$J/guard.sh" "$B" > "$L/guard.out" 2>&1 &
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
