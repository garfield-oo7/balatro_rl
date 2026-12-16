#!/bin/bash
# Automated invariant checks before the v3.1 tests launch (run from the job copy jobs/v31t/run with the job's Python):
# 1. env.sh's recipe for copy 1 of each arm equals V31L / V31S in tests/test_v3_trainer.py without --stop-at, with
#    --timesteps 5000000 and the lane smoke's thread counts; the test's own check that each differs from V31 only in
#    its flag and run name passes;
# 2. no leftover of v3.1's job names in these scripts' code (comments may cite ../v31);
# 3. bash -n on every script; the dry run of the supervisor (dryrun.sh) passes. Exits 1 on any failure.
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"; cd "$J/run"; fail=0
for A in L S; do
  diff <(recipe_args 1 $A) <($PY -c "
import sys; sys.path[:0] = ['tests', 'scripts']
from test_v3_trainer import V31$A
a = list(V31$A); i = a.index('--stop-at'); del a[i:i + 2]
for k, v in (('--torch-threads', '$TORCH_THREADS'), ('--native-threads', '$NATIVE_THREADS'), ('--timesteps', '5000000')): a[a.index(k) + 1] = v
print('\n'.join(a))") \
    && echo "recipe $A: env.sh = V31$A - --stop-at, --timesteps 5000000 (threads $TORCH_THREADS/$NATIVE_THREADS)" || { echo "FAIL recipe $A differs"; fail=1; }
done
$PY -m pytest -q -p no:cacheprovider tests/test_v3_trainer.py -k "v31_arm_recipes or v31_recipe_is_a2" || fail=1
grep -nE "jobs/v31([^t]|$)|py-v31trun|supervisor_v31[.]sh|guard_v31[.]sh|balatro[.]v31[.]|v3_1_s\[|logs/v3_1_s" $(ls "$here"/*.sh | grep -v prelaunch_check) | grep -vE '^[^:]+:[0-9]+:[[:space:]]*#' && { echo "FAIL v3.1 leftovers"; fail=1; }
for f in "$here"/*.sh; do bash -n "$f" || { echo "FAIL syntax $f"; fail=1; }; done
t=$(mktemp -d); bash "$here/dryrun.sh" "$t" > "$t/dryrun.out" 2>&1 && echo "dry run: PASS ($t/dryrun.out)" || { echo "FAIL dry run: $t/dryrun.out"; fail=1; }
echo "PRELAUNCH $([ $fail = 0 ] && echo PASS || echo FAIL)"; exit $fail
