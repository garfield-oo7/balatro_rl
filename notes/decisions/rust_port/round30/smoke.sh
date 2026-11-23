#!/bin/bash
# Round 30 smoke (round30_plan.md 7.1 + amendment A1.6), one machine: the treatment LHF2RR78DCAOa4 plays the frozen
# smoke list (lists/smoke.txt, 24 pairs over the three copies) on the Round 30 smoke route with this run's own empty
# BALATRO_CRASH_DIR, then finalizes the out with its list and writes its sha256 list. Run once on the Mac and once on
# Linux (identity partner); the readout (round30_check.py smoke) runs on Linux after the Mac out and crash dir are
# copied over. Round 29's smoke.sh pattern; no LHF_H2_CHECK (a Round 29 smoke-only check).
#   usage: smoke.sh BUILD_HEAD MACHINE(mac|linux) WORKERS PYTHON [TAG]
#   TAG (default "smoke") names the out, crash dir and markers. TAG smoke_ext plays lists/smoke_ext.txt, only after
#   the checker writes the smoke-extension receipt: pass it as RECEIPT and RECEIPT_SHA256 in the environment.
# Never reuses an out or crash dir: a second attempt needs a new TAG, logged.
set -u
H=$1; M=$2; W=$3; PY0=$4; TAG=${5:-smoke}
R=$HOME/personal_projects/balatro_rl/jobs/round30; O=$R/out; mkdir -p $O; cd $R/run || exit 1
LD=notes/decisions/rust_port/round30/lists
case $TAG in
  smoke*ext*) L=$LD/smoke_ext.txt; LS=f2d0e54a0e5f1fe549c7dd82549a5eb8e371bf4615e5bacd1e71cf60a27261c7 ;;
  *)          L=$LD/smoke.txt;     LS=a37551d5fb3a1fd306d345a04a2e03d98ea3c477931e104d059a590fb1a40513 ;;
esac
OUT=$O/${TAG}_$M; CD=$R/crash/${TAG}_$M; S=$O/${TAG}_${M}_status.txt
st() { echo "$(date -u +%FT%TZ) $*" >> $S; }
fail() { st "FAILED $*"; touch $O/${TAG}_${M}_FAILED; exit 1; }
[ ! -e $OUT ] || fail "$OUT exists; use a new TAG"
[ ! -e $CD ] || fail "$CD exists; use a new TAG"
mkdir -p $CD
[ "$(git rev-parse HEAD)" = "$H" ] || fail "job copy HEAD $(git rev-parse HEAD) is not $H"
[ -z "$(git status --porcelain --untracked-files=no)" ] || fail "job copy has tracked changes"
if [ "$M" = mac ]; then
  pmset -g batt | head -1 | grep -q "AC Power" || { st "WAIT_AC $(pmset -g batt | head -1)"; touch $O/${TAG}_${M}_WAIT_AC; exit 2; }
  st "power: $(pmset -g batt | head -1)"
fi
st "uptime: $(uptime)"
$PY0 scripts/machine.py >> $S 2>&1
EXTRA=()
[ -n "${RECEIPT:-}" ] && EXTRA=(--round30-receipt "$RECEIPT" --round30-receipt-sha256 "$RECEIPT_SHA256")
st "treatment start W=$W crash_dir=$CD list=$L"
T0=$(date +%s)
env OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 BALATRO_CRASH_DIR=$CD $PY0 scripts/rust_shop_panel.py \
  --round30-production smoke --round30-head $H --lh-deal-list $L --list-sha256 $LS ${EXTRA[@]+"${EXTRA[@]}"} \
  --arms LHF2RR78DCAOa4 --agents shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2 --workers $W --chunks 4 --out $OUT \
  > $O/${TAG}_${M}.log 2>&1 || fail "treatment rc=$?"
st "treatment done wall_seconds=$(( $(date +%s) - T0 ))"
env PYTHONDONTWRITEBYTECODE=1 $PY0 scripts/finalize_panel.py $OUT --list $L > $O/${TAG}_${M}_finalize.log 2>&1 \
  || fail "finalize rc=$?"
st "finalized"
( cd $OUT && find . -type f | LC_ALL=C sort | while read -r f; do
    if command -v sha256sum >/dev/null; then sha256sum "$f"; else shasum -a 256 "$f"; fi; done ) > $O/${TAG}_${M}.sha256
st "sha256 list $(wc -l < $O/${TAG}_${M}.sha256) files; crash dir files: $(ls -A $CD | tr '\n' ' ')"
touch $O/${TAG}_${M}_DONE
