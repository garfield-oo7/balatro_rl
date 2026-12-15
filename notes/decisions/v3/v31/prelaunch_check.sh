#!/bin/bash
# Automated invariant checks before the v3.1 launch (run from the job copy jobs/v31/run with the job's Python setup):
# 1. env.sh's recipe for copy 1 equals V31 in tests/test_v3_trainer.py without --stop-at (owner, 14 Dec) plus
#    --keep-ckpt-at 500000 and the lane smoke's thread counts; the test's own check that V31 differs from ABLATION_A2
#    only in policy, hand_cap and run_name passes;
# 2. no leftover of A2's names in the v3.1 scripts;
# 3. bash -n on every script; the dry run of the supervisor (dryrun.sh) passes all its checks. Exits 1 on any failure.
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"; cd "$J/run"; fail=0
diff <(recipe_args 1) <($PY -c "
import sys; sys.path[:0] = ['tests', 'scripts']
from test_v3_trainer import V31
a = list(V31); i = a.index('--stop-at'); del a[i:i + 2]
for k, v in (('--torch-threads', '$TORCH_THREADS'), ('--native-threads', '$NATIVE_THREADS')): a[a.index(k) + 1] = v
print('\n'.join(a + ['--keep-ckpt-at', '500000']))") \
  && echo "recipe: env.sh = V31 - --stop-at + --keep-ckpt-at 500000 (threads $TORCH_THREADS/$NATIVE_THREADS)" || { echo "FAIL recipe differs"; fail=1; }
$PY -m pytest -q tests/test_v3_trainer.py -k "recipe_command_lines or v31_recipe_is_a2" || fail=1
grep -nE "py-v3a2|v3_0_short|jobs/v3a2|v3a2|STOP_AT|window.env" $(ls "$here"/*.sh | grep -v prelaunch_check) && { echo "FAIL A2 leftovers"; fail=1; }
for f in "$here"/*.sh; do bash -n "$f" || { echo "FAIL syntax $f"; fail=1; }; done
t=$(mktemp -d); bash "$here/dryrun.sh" "$t" > "$t/dryrun.out" 2>&1 && echo "dry run: PASS ($t/dryrun.out)" || { echo "FAIL dry run: $t/dryrun.out"; fail=1; }
echo "PRELAUNCH $([ $fail = 0 ] && echo PASS || echo FAIL)"; exit $fail
