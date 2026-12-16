#!/bin/bash
# Q2/Q4/Q5: exact replays of one update per checkpoint, both runs, 3 copies. One process at a time, 2 threads, nice 10.
cd /private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-v3-1-build-55f8aa3092516fb0/27560b11-e90b-43e6-9129-95f31d6126a9/scratchpad/dd
P="env OMP_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1 nice -n 10 /Users/garfield007/personal_projects/balatro_rl/.venvs/py-v31run/bin/python -u -W ignore /Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/deep_dive/training/update_probe.py --lr-mults 1,0.5"
for T in 10027008 5013504 20004864 15040512 1032192 2015232 25018368 29982720; do
  for K in 1 2 3; do
    [ -f up_v31_${T}_s$K.json ] || $P --seed $K --zip /Users/garfield007/personal_projects/balatro_rl/jobs/v31/run/runs/jackdaw_0.2.3/v3_1_s$K/ckpt/ppo_${T}_steps.zip --out up_v31_${T}_s$K.json
    [ -f up_a2_${T}_s$K.json ] || $P --seed $K --zip /Users/garfield007/personal_projects/balatro_rl/jobs/v3a2/run/runs/jackdaw_0.2.3/v3_0_short_s$K/ckpt/ppo_${T}_steps.zip --out up_a2_${T}_s$K.json
  done
done
echo QUEUE_UPDATES DONE
