#!/bin/bash
cd /private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-v3-1-build-55f8aa3092516fb0/27560b11-e90b-43e6-9129-95f31d6126a9/scratchpad/kl
P="env OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 nice -n 10 /Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/.venvs/py-v31/bin/python -u -W ignore /Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/kl_analysis/probe.py"
A2=/Users/garfield007/personal_projects/balatro_rl/jobs/v3a2/run/runs/jackdaw_0.2.3
VA2=asrun,base,freeze_trunk,freeze_action_net,detach_an_hand,freeze_head,freeze_menu,freeze_shop,headlr4
VV=asrun,add_an_hand,base,freeze_trunk,freeze_action_net,freeze_head,freeze_menu,freeze_shop,headlr4
$P update --zip $A2/v3_0_short_s1/ckpt/ppo_540672_steps.zip --seed 1 --out upd_a2_540k_s1.json --variants asrun,detach_an_hand,base,freeze_trunk,freeze_action_net,freeze_head,freeze_menu,freeze_shop,headlr4
$P update --zip /private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-v3-1-build-55f8aa3092516fb0/27560b11-e90b-43e6-9129-95f31d6126a9/scratchpad/kl/ckpt/s1/ppo_540672_steps.zip --seed 1 --out upd_v31_540k_s1.json --variants $VV
$P update --fresh v3 --seed 1 --out upd_a2_0k_s1.json --variants $VA2
$P update --fresh v31 --seed 1 --out upd_v31_0k_s1.json --variants $VV
for K in 2 3; do
  $P update --zip $A2/v3_0_short_s$K/ckpt/ppo_540672_steps.zip --seed $K --out upd_a2_540k_s$K.json --variants asrun,base,freeze_action_net,detach_an_hand,freeze_head
  $P update --zip /private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-v3-1-build-55f8aa3092516fb0/27560b11-e90b-43e6-9129-95f31d6126a9/scratchpad/kl/ckpt/s$K/ppo_540672_steps.zip --seed $K --out upd_v31_540k_s$K.json --variants asrun,base,freeze_action_net,add_an_hand,freeze_head
  $P update --fresh v3 --seed $K --out upd_a2_0k_s$K.json --variants asrun,base,detach_an_hand
  $P update --fresh v31 --seed $K --out upd_v31_0k_s$K.json --variants asrun,base,add_an_hand
done
echo QUEUE1 DONE
