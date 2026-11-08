#!/bin/bash
# ft01 facts: shop pool 4 alone (20k), then two pool-4 runs side by side (20k each, seeds 1 and 2 clones) and then three
cd /home/lostcase/personal_projects/balatro_rl
run() { # name src seed
  /usr/bin/time -v .balatro/bin/python scripts/train_ppo_baseline.py --resume $2 --timesteps 20000 \
    --n-envs 8 --seed $3 --discard-menu --discard-draws 6 --actions 640 --seed-in-prefix --subproc --shop C --shop-pool 4 \
    --torch-threads 1 --run-name $1 > logs/$1.log 2>&1
}
run ft01_smoke_pool4 runs/ft01_smoke_src/final.zip 1
run ft01_smoke_lane2a runs/ft01_smoke_src/final.zip 1 & run ft01_smoke_lane2b runs/gapw01_s2/final.zip 2 & wait
run ft01_smoke_lane3a runs/ft01_smoke_src/final.zip 1 & run ft01_smoke_lane3b runs/gapw01_s2/final.zip 2 & run ft01_smoke_lane3c runs/gapw01_s3/final.zip 3 & wait
