#!/bin/bash
# shop09 runs: pre-registration section C steps 1-5 (frozen at 70731034). Usage: launch.sh [fresh|resume]
# Status file: one line per step with its exit code, ALLDONE at the end. Stops by itself on the frozen stop rules.
MODE=${1:-fresh}
R=~/jru/shop09_run; S=$R/status.txt; P=~/jru/venvs/py-rust023/bin/python
cd $R/wt || { echo "nowt" >> $S; exit 1; }
echo $$ > $R/launcher.pid
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> $S; }
st "start mode=$MODE pid=$$ head=$(git rev-parse HEAD)"
# 1. pins
$P scripts/shop09_check.py verify-manifest > $R/step1_manifest.txt 2>&1; rc=$?
st "step1 verify-manifest exit=$rc"
[ $rc -eq 0 ] || { st "STOP pin mismatch (manifest)"; exit 1; }
h=$(shasum -a 256 notes/decisions/rust_port/shop09/expected_identities.json | cut -d' ' -f1)
st "step1 expected_identities sha256=$h"
[ "$h" = aa597138825dd71a6955d978fa7795779ed6028a9063f4c97cf53b48203ad333 ] || { st "STOP pin mismatch (identities)"; exit 1; }
d=$($P -c 'import sys; sys.path.insert(0,"scripts"); import public_view as pv; print(pv.digest())' 2>>$R/step1_manifest.txt)
st "step1 digest=$d"
[ "$d" = 7d6e289596972040c4f5ca082a0321488bdee785b700c3f759ca685051e50357 ] || { st "STOP pin mismatch (digest)"; exit 1; }
# 2. panel
if [ "$MODE" = fresh ]; then
  $P scripts/rust_shop_panel.py --agents shop04c_s1+ov2 shop04c_s2+ov2 shop04c_s3+ov2 --arms A AO --workers 9 \
      --out $R/panel --fresh > $R/panel.log 2>&1; rc=$?
else
  echo "=== resume $(date -u +%Y-%m-%dT%H:%M:%SZ) ===" >> $R/panel.log
  $P scripts/rust_shop_panel.py --agents shop04c_s1+ov2 shop04c_s2+ov2 shop04c_s3+ov2 --arms A AO --workers 9 \
      --out $R/panel >> $R/panel.log 2>&1; rc=$?
fi
st "step2 panel exit=$rc"
[ $rc -eq 0 ] || { st "STOP panel failed"; exit 1; }
# 3. validity
$P scripts/shop09_check.py validity --expected notes/decisions/rust_port/shop09/expected_identities.json \
    --results $R/panel/results.json --json-out $R/validity.json > $R/step3_validity.txt 2>&1; rc=$?
st "step3 validity exit=$rc"
[ $rc -eq 0 ] || { st "STOP validity FAIL: nothing recorded"; exit 1; }
# 4. record from the validated file
shasum -a 256 $R/panel/results.json > $R/results.sha256
st "step4 results sha256=$(cut -d' ' -f1 $R/results.sha256)"
$P scripts/rust_shop_panel.py --agents shop04c_s1+ov2 shop04c_s2+ov2 shop04c_s3+ov2 --arms A AO \
    --record --record-from $R/panel/results.json --export-arm-a --entry "shop09 obs v2 re-evaluation" >> $R/panel.log 2>&1; rc=$?
st "step4 record exit=$rc"
[ $rc -eq 0 ] || { st "STOP record failed"; exit 1; }
shasum -a 256 -c $R/results.sha256 >> $S 2>&1; rc=$?
st "step4 shasum-check exit=$rc"
[ $rc -eq 0 ] || { st "STOP results.json changed by record"; exit 1; }
# 5. verdict (0 KEEP_BASE, 2 ESCALATE_TO_OWNER, 1 refused)
$P scripts/shop09_check.py verdict --validity $R/validity.json \
    --expected notes/decisions/rust_port/shop09/expected_identities.json --results $R/panel/results.json \
    --per-seed data/jackdaw_0.2.3/per_seed.csv --out $R/readout > $R/step5_verdict.txt 2>&1; rc=$?
case $rc in 0) v=KEEP_BASE;; 2) v=ESCALATE_TO_OWNER;; 1) v=REFUSED;; *) v=UNKNOWN;; esac
st "step5 verdict exit=$rc $v"
st "ALLDONE"
