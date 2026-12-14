#!/bin/bash
# Automated invariant checks before an A2 night (run from the job copy jobs/v3a2/run with the A2 Python setup):
# 1. env.sh's recipe for copy 1 equals ABLATION_A2 in tests/test_v3_trainer.py plus --keep-ckpt-at 500000, and the
#    test's own check that A2 differs from v3.0's RECIPE only in gamma, gae_lambda and run_name passes;
# 2. no leftover of night 2's names or times in the A2 scripts;
# 3. bash -n on every script; the dry run of the supervisor (dryrun.sh) passes its five scenarios.
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"; cd "$J/run"; fail=0
diff <(recipe_args 1) <($PY -c "import sys; sys.path[:0]=['tests','scripts']; from test_v3_trainer import ABLATION_A2; print('\n'.join(ABLATION_A2 + ['--keep-ckpt-at', '500000']))") \
  && echo "recipe: env.sh = ABLATION_A2 + --keep-ckpt-at 500000" || { echo "FAIL recipe differs"; fail=1; }
$PY -m pytest -q tests/test_v3_trainer.py -k recipe_command_lines || fail=1
grep -nE "py-v3/|legacy|myopic|v3a/|0930|0950|09:40" $(ls "$here"/*.sh | grep -v prelaunch_check) && { echo "FAIL night-2 leftovers"; fail=1; }
for f in "$here"/*.sh; do bash -n "$f" || { echo "FAIL syntax $f"; fail=1; }; done
t=$(mktemp -d); bash "$here/dryrun.sh" "$t" > "$t/dryrun.out" 2>&1
grep -qE "TIMEOUT|LEFTOVER" "$t/dryrun.out" || [ "$(grep -c "supervisor done" "$t/dryrun.out")" != 1 ] && { echo "FAIL dry run: $t/dryrun.out"; fail=1; } || echo "dry run: PASS ($t/dryrun.out)"
echo "PRELAUNCH $([ $fail = 0 ] && echo PASS || echo FAIL)"
