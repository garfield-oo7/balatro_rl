#!/bin/bash
# ft01 facts: 20k-step steps/s smoke of the fine-tune command on a copy of gapw01_s1, shop pool 0 then 2
cd /home/lostcase/personal_projects/balatro_rl
for pool in 0 2; do
  /usr/bin/time -v .balatro/bin/python scripts/train_ppo_baseline.py --resume runs/ft01_smoke_src/final.zip --timesteps 20000 \
    --n-envs 8 --seed 1 --discard-menu --discard-draws 6 --actions 640 --seed-in-prefix --subproc --shop C --shop-pool $pool \
    --torch-threads 1 --run-name ft01_smoke_pool$pool > logs/ft01_smoke_pool$pool.log 2>&1
done
