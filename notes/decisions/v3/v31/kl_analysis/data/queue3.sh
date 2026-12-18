#!/bin/bash
cd /private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-v3-1-build-55f8aa3092516fb0/27560b11-e90b-43e6-9129-95f31d6126a9/scratchpad/kl
P="env OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 nice -n 10 /Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/.venvs/py-v31/bin/python -u -W ignore /Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/kl_analysis/probe.py"
A2=/Users/garfield007/personal_projects/balatro_rl/jobs/v3a2/run/runs/jackdaw_0.2.3
$P update --zip $A2/v3_0_short_s1/ckpt/ppo_540672_steps.zip --seed 1 --out asrun_a2_540k_s1.json --variants asrun
$P update --zip /private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-v3-1-build-55f8aa3092516fb0/27560b11-e90b-43e6-9129-95f31d6126a9/scratchpad/kl/ckpt/s1/ppo_540672_steps.zip --seed 1 --out asrun_v31_540k_s1.json --variants asrun
$P pair --steps 512 --envs 8 --seed 1 --old /private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-v3-1-build-55f8aa3092516fb0/27560b11-e90b-43e6-9129-95f31d6126a9/scratchpad/kl/ckpt/s1/ppo_2310144_steps.zip --new /private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-v3-1-build-55f8aa3092516fb0/27560b11-e90b-43e6-9129-95f31d6126a9/scratchpad/kl/ckpt/s1/ppo_2359296_steps.zip --out pair_v31_2310k_s1.json
$P update --zip $A2/v3_0_short_s1/ckpt/ppo_2015232_steps.zip --seed 1 --out upd_a2_2015k_s1.json --variants asrun,base
$P update --zip /private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-v3-1-build-55f8aa3092516fb0/27560b11-e90b-43e6-9129-95f31d6126a9/scratchpad/kl/ckpt/s1/ppo_2015232_steps.zip --seed 1 --out upd_v31_2015k_s1.json --variants asrun,base
echo QUEUE3 DONE
