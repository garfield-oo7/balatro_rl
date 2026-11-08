#!/usr/bin/env bash
# shop03 facts: steps/s and first-update health of an UNFROZEN resume of shop02_s1 (no --freeze-trunk), lr 1e-4,
# entropy 0.01, own shop. 30,720 steps each (15 rollouts at 4 envs, 12 at 5). Training deals only; never evaluated.
set -euo pipefail
cd "$(dirname "$0")/../../.."
PY=.balatro/bin/python
COMMON="--resume runs/shop02_s1/final.zip --shop-actions --discard-menu --actions 640 --seed-in-prefix --subproc --resume-lr 1e-4 --resume-ent-coef 0.01 --torch-threads 4 --seed 1"
$PY scripts/train_ppo_baseline.py $COMMON --n-envs 4 --timesteps $((1001472 + 30720)) --run-name shop03_smoke_a > logs/shop03/facts/smoke_a.log 2>&1
$PY scripts/train_ppo_baseline.py $COMMON --n-envs 5 --timesteps $((1001472 + 30720)) --run-name shop03_smoke_b > logs/shop03/facts/smoke_b.log 2>&1
touch logs/shop03/facts/smoke.done
