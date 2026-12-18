#!/bin/bash
cd /private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-v3-1-build-55f8aa3092516fb0/27560b11-e90b-43e6-9129-95f31d6126a9/scratchpad/kl
until grep -q "QUEUE1 DONE" queue1.log && [ -f ckpt/s1/ppo_1081344_steps.zip ] && [ -f ckpt/s3/ppo_1081344_steps.zip ] && [ -f ckpt/s2/ppo_1081344_steps.zip ]; do sleep 20; done
P="env OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 nice -n 10 /Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/.venvs/py-v31/bin/python -u -W ignore /Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/kl_analysis/probe.py pair --steps 512 --envs 8"
A2=/Users/garfield007/personal_projects/balatro_rl/jobs/v3a2/run/runs/jackdaw_0.2.3
C=/private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-v3-1-build-55f8aa3092516fb0/27560b11-e90b-43e6-9129-95f31d6126a9/scratchpad/kl/ckpt
$P --seed 1 --old $C/s1/ppo_245760_steps.zip --new $C/s1/ppo_294912_steps.zip --out pair_v31_245k_s1.json
for K in 1 2 3; do
  $P --seed $K --old $C/s$K/ppo_491520_steps.zip --new $C/s$K/ppo_540672_steps.zip --out pair_v31_491k_s$K.json
  $P --seed $K --old $C/s$K/ppo_540672_steps.zip --new $C/s$K/ppo_1032192_steps.zip --out pair_v31_540k_s$K.json
  $P --seed $K --old $A2/v3_0_short_s$K/ckpt/ppo_540672_steps.zip --new $A2/v3_0_short_s$K/ckpt/ppo_1032192_steps.zip --out pair_a2_540k_s$K.json
  $P --seed $K --old $C/s$K/ppo_1032192_steps.zip --new $C/s$K/ppo_1081344_steps.zip --out pair_v31_1032k_s$K.json
  $P --seed $K --old $A2/v3_0_short_s$K/ckpt/ppo_1032192_steps.zip --new $A2/v3_0_short_s$K/ckpt/ppo_2015232_steps.zip --out pair_a2_1032k_s$K.json
done
echo QUEUE2 DONE
