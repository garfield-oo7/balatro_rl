#!/bin/bash
# A2 drift re-run after the saturation fix (count only populated slots in A2's slot head). Same fixed set, same seeds.
cd /private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-v3-1-build-55f8aa3092516fb0/27560b11-e90b-43e6-9129-95f31d6126a9/scratchpad/dd
PY="env OMP_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1 nice -n 10 /Users/garfield007/personal_projects/balatro_rl/.venvs/py-v31run/bin/python -u -W ignore"
for K in 1 2 3; do $PY /Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/deep_dive/training/drift.py --steps 512 --run a2 --seed $K --out /private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-v3-1-build-55f8aa3092516fb0/27560b11-e90b-43e6-9129-95f31d6126a9/scratchpad/dd/drift2_a2_s$K.json; done
echo QUEUE4 DONE
