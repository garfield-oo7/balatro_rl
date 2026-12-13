#!/bin/bash
# Ablation A (v3.0-myopic), 13 Dec 2026: ABLATION_A from tests/test_v3_trainer.py at e89087c3 = v3.0's RECIPE with only
# --gamma 0.99 --gae-lambda 0.95 --reward legacy and the run name changed; seeds 1 2 3 (v3.0's seeds: same deal streams).
# 30M schedule and steps as v3.0. --stop-at 09:40 SGT is a backstop only (expected finish about 02:30 SGT).
# TZ=Asia/Singapore so --stop-at means SGT (the Mac's zone is Asia/Kolkata).
set -euo pipefail
cd ~/personal_projects/balatro_rl/jobs/v3a/run
mkdir -p logs
for K in 1 2 3; do
  nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i env TZ=Asia/Singapore .venvs/py-v3/bin/python scripts/train_ppo_baseline.py \
    --policy v3 --native --discard-menu --shop-actions --obs-version v3 --actions 2304 \
    --max-steps 1000 --shop-visit-cap 30 --reward legacy --n-envs 8 --n-steps 1024 \
    --batch-size 2048 --n-epochs 5 --gamma 0.99 --gae-lambda 0.95 --lr 3e-4 \
    --lr-schedule linear --lr-final 3e-5 --ent-coef 0.03 --ent-schedule linear \
    --ent-final 0.005 --schedule-steps 30000000 --timesteps 30000000 --norm-reward \
    --joker-layer ao1 --seed-in-prefix --seed $K --keep-ckpt 2 --stop-at 09:40 \
    --torch-threads 2 --native-threads 3 --run-name v3_0_myopic_s$K --keep-ckpt-at 500000 \
    > logs/v3_0_myopic_s$K.log 2>&1 < /dev/null &
  echo "s$K pid $!"
done
