#!/bin/bash
# Round 29 smoke (round29_plan.md section 7), one machine: the treatment LHF2RR78AOa4 plays the frozen initial list
# (lists/smoke.txt, 24 pairs over the three copies) through the production list route with the live H2 check on, then
# finalizes the output with its list. Run on the Mac (owner, 21 Nov: Mac when idle and on charge) and on Linux (the
# Linux-Mac identity partner). The readout (round29_check.py smoke) runs on Linux after the Mac out is copied over.
#   usage: smoke.sh BUILD_HEAD MACHINE(mac|linux) WORKERS PYTHON   (both machines: --chunks 4, 12 pieces of 1-2 games)
set -u
H=$1; M=$2; W=$3; PY0=$4
R=$HOME/personal_projects/balatro_rl/jobs/round29; O=$R/out; mkdir -p $O; cd $R/run || exit 1
PY="env OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 LHF_H2_CHECK=1 $PY0"
L=notes/decisions/rust_port/round29/lists/smoke.txt
LS=65014d390944631ecfed4461ff9fea1750b357c19af7bc2009e450539a4d845b
OUT=$O/smoke_$M
st() { echo "$(date -u +%FT%TZ) $*" >> $O/smoke_${M}_status.txt; }
fail() { st "FAILED $*"; touch $O/smoke_${M}_FAILED; exit 1; }
[ "$(git rev-parse HEAD)" = "$H" ] || fail "job copy HEAD $(git rev-parse HEAD) is not $H"
[ -z "$(git status --porcelain --untracked-files=no)" ] || fail "job copy has tracked changes"
if [ "$M" = mac ]; then
  pmset -g batt | head -1 | grep -q "AC Power" || { st "WAIT_AC $(pmset -g batt | head -1)"; touch $O/smoke_${M}_WAIT_AC; exit 2; }
  st "power: $(pmset -g batt | head -1)"
fi
st "uptime: $(uptime)"
$PY0 scripts/machine.py >> $O/smoke_${M}_status.txt 2>&1
st "treatment start W=$W"
$PY scripts/rust_shop_panel.py --round29-production smoke --round29-head $H --lh-deal-list $L --list-sha256 $LS \
  --arms LHF2RR78AOa4 --agents shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2 --workers $W --chunks 4 --out $OUT \
  > $O/smoke_${M}.log 2>&1 || fail "treatment rc=$?"
st "treatment done"
env PYTHONDONTWRITEBYTECODE=1 $PY0 scripts/finalize_panel.py $OUT --list $L > $O/smoke_${M}_finalize.log 2>&1 \
  || fail "finalize rc=$?"
st "finalized"
( cd $OUT && find . -type f | LC_ALL=C sort | while read -r f; do
    if command -v sha256sum >/dev/null; then sha256sum "$f"; else shasum -a 256 "$f"; fi; done ) > $O/smoke_${M}.sha256
st "sha256 list $(wc -l < $O/smoke_${M}.sha256) files"
touch $O/smoke_${M}_DONE
