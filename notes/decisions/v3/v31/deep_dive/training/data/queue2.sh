#!/bin/bash
# After queue_updates.sh: the weights sweep, the fixed-set drift per copy, then module-KL replays at 5M, 10M, 20M.
cd /private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-v3-1-build-55f8aa3092516fb0/27560b11-e90b-43e6-9129-95f31d6126a9/scratchpad/dd
until grep -q "QUEUE_UPDATES DONE" queue_updates.log; do sleep 20; done
PY="env OMP_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1 nice -n 10 /Users/garfield007/personal_projects/balatro_rl/.venvs/py-v31run/bin/python -u -W ignore"
$PY /Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/deep_dive/training/param_sweep.py /private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-v3-1-build-55f8aa3092516fb0/27560b11-e90b-43e6-9129-95f31d6126a9/scratchpad/dd/param_sweep.csv
for K in 1 2 3; do for R in v31 a2; do
  [ -f drift_${R}_s$K.json ] || /usr/bin/time -l $PY /Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/deep_dive/training/drift.py --run $R --seed $K --out /private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-v3-1-build-55f8aa3092516fb0/27560b11-e90b-43e6-9129-95f31d6126a9/scratchpad/dd/drift_${R}_s$K.json
done; done
for T in 10027008 5013504 20004864; do for K in 1 2 3; do
  [ -f mk_v31_${T}_s$K.json ] || $PY /Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/deep_dive/training/update_probe.py --module-kl --seed $K --zip /Users/garfield007/personal_projects/balatro_rl/jobs/v31/run/runs/jackdaw_0.2.3/v3_1_s$K/ckpt/ppo_${T}_steps.zip --out mk_v31_${T}_s$K.json
  [ -f mk_a2_${T}_s$K.json ] || $PY /Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/deep_dive/training/update_probe.py --module-kl --seed $K --zip /Users/garfield007/personal_projects/balatro_rl/jobs/v3a2/run/runs/jackdaw_0.2.3/v3_0_short_s$K/ckpt/ppo_${T}_steps.zip --out mk_a2_${T}_s$K.json
done; done
echo QUEUE2 DONE
