#!/bin/bash
# After queue2.sh: the fixed-set drift per copy (8,192 decisions each).
cd /private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-v3-1-build-55f8aa3092516fb0/27560b11-e90b-43e6-9129-95f31d6126a9/scratchpad/dd
until grep -q "QUEUE2 DONE" queue2.log; do sleep 20; done
PY="env OMP_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1 nice -n 10 /Users/garfield007/personal_projects/balatro_rl/.venvs/py-v31run/bin/python -u -W ignore"
for K in 1 2 3; do for R in v31 a2; do
  [ -f drift_${R}_s$K.json ] || /usr/bin/time -l $PY /Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/deep_dive/training/drift.py --steps 512 --run $R --seed $K --out /private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-v3-1-build-55f8aa3092516fb0/27560b11-e90b-43e6-9129-95f31d6126a9/scratchpad/dd/drift_${R}_s$K.json
done; done
echo QUEUE3 DONE
