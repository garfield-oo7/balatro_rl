#!/usr/bin/env bash
# shop02 second smoke (owner round 2 Q5; advisor plan item 3): frozen trunk, lr 1e-4, throughput of 4 vs 5 envs at 4
# learner threads (~5 min each), then a frozen resume from smoke a's own zip (crash-recovery path). Never evaluated.
set -u
cd /home/lostcase/personal_projects/balatro_rl
PY=.balatro/bin/python
COMMON="--shop-actions --discard-menu --actions 640 --seed-in-prefix --subproc --freeze-trunk --resume-lr 1e-4 --resume-ent-coef 0.01 --seed 91"
$PY scripts/train_ppo_baseline.py --resume runs/shop01b_s1/final.zip $COMMON --timesteps 30720 --n-envs 4 --torch-threads 4 --run-name shop02_smoke2a > logs/shop02/smoke2a.log 2>&1
$PY scripts/train_ppo_baseline.py --resume runs/shop01b_s1/final.zip $COMMON --timesteps 30720 --n-envs 5 --torch-threads 4 --run-name shop02_smoke2b > logs/shop02/smoke2b.log 2>&1
$PY scripts/train_ppo_baseline.py --resume runs/shop02_smoke2a/final.zip $COMMON --timesteps 34816 --n-envs 4 --torch-threads 4 --run-name shop02_smoke2a > logs/shop02/smoke2c_resume.log 2>&1
echo "smoke2 done $(date -u +%FT%TZ)" >> logs/shop02/smoke2.done
