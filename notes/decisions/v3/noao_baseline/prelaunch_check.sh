#!/bin/bash
# Automated checks before every No-AO baseline night, in the job copy jobs/v3noao/run with its Python (install_night.sh
# runs it and refuses the night on FAIL). Exits 1 on any failure. Prints, for the launch log:
# 0. the pmset -g batt line;
# 1. env.sh's recipe for copy 1 = NO_AO in tests/test_v3_trainer.py without --stop-at 07:40, plus --keep-ckpt-at
#    15000000; the test's own NO_AO checks pass;
# 2. engine: the job's Python imports jackdaw 1.3.0 as an official wheel with sha256 PIN_WHEEL; the loaded
#    balatro_native is this job copy's own build (under run/native/python), its sha256 printed; its JACKDAW_SHA, the
#    clone's HEAD (clean) and PIN_JACKDAW agree; public_view.digest() = PIN_DIGEST; native/ and the tracked files clean;
# 3. the golden record (golden_v123.py, BALATRO_SCORE_ROUTE=dict) gives PIN_GOLDEN;
# 4. on a resume (a copy's run folder exists): every manifest entry's engine block names the native route, PIN_JACKDAW,
#    PIN_DIGEST and native_dirty False, and records a module sha256 (printed beside the loaded one);
# 5. tests: test_jackdaw_pin, test_ao_rule, test_noao_smoke_check (minimum tests items 1 and 5);
# 6. no A2 leftover in this folder's scripts; bash -n on every script; the dry run (dryrun.sh) passes.
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"; cd "$J/run" || exit 1; fail=0
bad() { echo "FAIL $*"; fail=1; }
echo "pmset: $(pmset -g batt | tr '\n' ' ')"
echo "head: $(git rev-parse HEAD)"
diff <(recipe_args 1) <($PY -c "import sys; sys.path[:0]=['tests','scripts']; from test_v3_trainer import NO_AO; a = list(NO_AO); i = a.index('--stop-at'); del a[i:i + 2]; print('\n'.join(a + ['--keep-ckpt-at', '15000000']))") \
  && echo "recipe: env.sh = NO_AO without --stop-at 07:40, plus --keep-ckpt-at 15000000" || bad "recipe differs"
$PY -m pytest -q -p no:cacheprovider tests/test_v3_trainer.py -k "recipe_command_lines or no_ao" | tail -1 | grep -q " passed" || bad "test_v3_trainer NO_AO tests"
$PY - "$PIN_WHEEL" "$PIN_JACKDAW" "$PIN_DIGEST" <<'PYEOF' || fail=1
import hashlib, sys
from pathlib import Path
sys.path.insert(0, "scripts")
wheel, jackdaw, digest = sys.argv[1:]
import balatro_native as bn
import public_view as pv
from balatro_native import _native
from balatro_wrappers import engine_provenance
e = engine_provenance()
mod = Path(_native.__file__).resolve()
own = (Path.cwd() / "native" / "python").resolve()
print(f"module: {mod} sha256 {hashlib.sha256(mod.read_bytes()).hexdigest()}")
checks = {f"jackdaw wheel 1.3.0, official, sha256 {wheel[:8]}": (e["version"], e["official"], e["wheel_sha256"]) == ("1.3.0", True, wheel),
          f"module is this copy's build (under {own})": mod.is_relative_to(own),
          f"JACKDAW_SHA {jackdaw[:8]}": bn.JACKDAW_SHA == jackdaw,
          f"public_view.digest() {digest[:8]}": pv.digest() == digest}
for k, ok in checks.items():
    print(("ok   " if ok else "FAIL ") + k)
sys.exit(0 if all(checks.values()) else 1)
PYEOF
c=$(git -C native/third_party/jackdaw rev-parse HEAD 2>/dev/null)
[ "$c" = "$PIN_JACKDAW" ] && [ -z "$(git -C native/third_party/jackdaw status --porcelain)" ] && echo "ok   jackdaw clone at $c, clean" || bad "jackdaw clone at '$c' or not clean"
[ -z "$(git status --porcelain -- native)" ] && git diff --quiet HEAD && echo "ok   native/ and the tracked files clean" || bad "native/ or a tracked file changed: $(git status --porcelain --untracked-files=no | head -3)"
t=$(mktemp -d)
BALATRO_SCORE_ROUTE=dict $PY notes/decisions/v3/v31/golden_v123.py . $t/golden.jsonl v1,v2,v3 > $t/golden.log 2>&1
g=$(shasum -a 256 $t/golden.jsonl 2>/dev/null | cut -d' ' -f1)
[ "$g" = "$PIN_GOLDEN" ] && echo "ok   golden record $g ($(cat $t/golden.log | cut -d' ' -f2))" || bad "golden record '$g' ($t/golden.log)"
for K in $SEEDS; do
  m=$R/${RUN}_s$K/manifest.json; [ -f $m ] || continue
  $PY - $m "$PIN_JACKDAW" "$PIN_DIGEST" <<'PYEOF' || fail=1
import json, sys
m, jackdaw, digest = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3]
ok = True
for i, e in enumerate([m, *m.get("recoveries", [])]):
    g = e.get("engine") or {}
    good = (g.get("route"), g.get("jackdaw_source_commit"), g.get("v2_digest"), g.get("native_dirty")) == ("native", jackdaw, digest, False) and len(g.get("module_sha256") or "") == 64
    ok &= good
    print(f"{'ok  ' if good else 'FAIL'} resume: {sys.argv[1]} entry {i}: jackdaw {str(g.get('jackdaw_source_commit'))[:8]}, digest {str(g.get('v2_digest'))[:8]}, native_dirty {g.get('native_dirty')}, module {str(g.get('module_sha256'))[:8]}")
sys.exit(0 if ok else 1)
PYEOF
done
$PY -m pytest -q -p no:cacheprovider tests/test_jackdaw_pin.py tests/test_ao_rule.py tests/test_noao_smoke_check.py | tail -1 | tee $t/tests.txt | grep -q "passed" && ! grep -qE "failed|error" $t/tests.txt && echo "ok   tests: $(cat $t/tests.txt)" || bad "tests: $(cat $t/tests.txt)"
grep -nwE "v3a2|v3_0_short|jackdaw_0\.2\.3|ao1|500000|STOP_AT|stop-at|07:40|py-v3a2" $(ls "$here"/*.sh "$here"/*.py | grep -v prelaunch_check) && bad "A2 leftovers above"
for f in "$here"/*.sh; do bash -n "$f" || bad "syntax $f"; done
bash "$here/dryrun.sh" "$t/dry" > "$t/dryrun.out" 2>&1 && echo "ok   dry run: $(tail -1 $t/dryrun.out) ($t/dryrun.out)" || bad "dry run: $t/dryrun.out"
echo "PRELAUNCH $([ $fail = 0 ] && echo PASS || echo FAIL)"; exit $fail
