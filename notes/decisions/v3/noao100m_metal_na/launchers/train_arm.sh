#!/bin/bash
# Train one arm of the 3x100M No-AO Metal 4 NA validation (owner-approved 20 Dec 2026).
# usage: train_arm.sh exact|b1b2 [smoke]
#   exact: BALATRO_METAL_NA=1, fast tanh off (Run A)   b1b2: BALATRO_METAL_NA=1, B1+B2 fast tanh on (Run B)
#   smoke: one copy (s1), 16,384 steps, run name smoke_na_<arm>_s1 (throwaway check of the real launcher)
# Recipe = v3_noao100m_s1/manifest.json args; only the BALATRO_* switches differ.
set -u
ARM=$1; MODE=${2:-full}
case "$ARM" in exact) FT=0 ;; b1b2) FT=1 ;; *) echo "bad arm $ARM"; exit 2 ;; esac
H=/Users/garfield007/personal_projects/balatro_rl
J="$H/jobs/v3noao100m_na_$ARM"
cd "$J/run" || exit 1
mkdir -p logs
PY=".venvs/py-j130-fast/bin/python"
export BALATRO_MPS_HYBRID=1 BALATRO_AMX_ACTOR=1 BALATRO_METAL_TRAIN=1 BALATRO_PINGPONG=1 BALATRO_AMX_THREADS=2 \
  BALATRO_GPU_FLOCK=1 BALATRO_METAL_NA=1 BALATRO_METAL_FAST_TANH=$FT BALATRO_AMX_FAST_TANH=$FT
if [ "$MODE" = smoke ]; then RUN="smoke_na_$ARM"; STEPS=16384; SEEDS="1"; else RUN="v3_noao100m_na_$ARM"; STEPS=100000000; SEEDS="1 2 3"; fi
BATT=$(pmset -g batt | tr '\n' ' ')
echo "$(date -u +%FT%TZ) LAUNCH $RUN seeds=[$SEEDS] steps=$STEPS head=$(git rev-parse --short HEAD) env=$(env | grep '^BALATRO_' | sort | tr '\n' ' ') pmset: $BATT" | tee -a logs/supervisor.log

recipe_args() {
  local K=$1
  printf '%s\n' --policy v3 --obs-version v3 --reward v3 --native \
    --discard-menu --shop-actions --actions 2304 \
    --max-steps 1000 --shop-visit-cap 30 \
    --timesteps "$STEPS" --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 \
    --lr 0.0003 --lr-schedule linear --lr-final 3e-05 \
    --ent-coef 0.03 --ent-schedule linear --ent-final 0.005 \
    --schedule-steps 100000000 --gamma 0.99 --gae-lambda 0.95 --norm-reward \
    --seed-in-prefix --torch-threads 2 --native-threads 3 \
    --keep-ckpt 2 --keep-ckpt-at 30000000 60000000 \
    --seed "$K" --run-name "${RUN}_s$K"
}

pids=""
for K in $SEEDS; do
  caffeinate -i $PY scripts/train_ppo_baseline.py $(recipe_args "$K") > "logs/${RUN}_s$K.log" 2>&1 &
  pids="$pids $!"
  sleep 0.4
done
echo "$(date -u +%FT%TZ) PIDs:$pids" | tee -a logs/supervisor.log
gp=""
if [ "$MODE" != smoke ]; then
  bash "$H/jobs/v3noao100m_na/guard.sh" "$ARM" > logs/guard.out 2>&1 &
  gp=$!
  echo "$(date -u +%FT%TZ) Guard PID: $gp" | tee -a logs/supervisor.log
fi
rcs=""; bad=0
for p in $pids; do rc=0; wait "$p" || rc=$?; rcs="$rcs $rc"; [ "$rc" -eq 0 ] || bad=1; done
echo "$(date -u +%FT%TZ) EXITS:$rcs" | tee -a logs/supervisor.log
[ -n "$gp" ] && kill "$gp" 2>/dev/null
[ -f logs/guard.STOPPED ] && bad=1
exit $bad
