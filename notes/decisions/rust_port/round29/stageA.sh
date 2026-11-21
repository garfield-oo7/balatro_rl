#!/bin/bash
# Round 29 Stage A (round29_plan.md section 7) on the Mac only, build head H, after the smoke PASS receipt:
# the treatment LHF2RR78AOa4 on lists/stageA_treatment.txt (697 eligible pairs + 30 skip-check pairs), then the
# control rerun LH2RR78AOa4 on lists/stageA_rerun.txt (36 pairs). Power gate (Round 27's stageA.sh pattern, plan
# section 9): pmset before each job; on battery the running job is paused (kill -STOP of its process group) and
# WAIT_AC written, resumed on AC or while PERMIT_BATTERY (owner yes) exists. A partial job stays on the Mac.
#   usage: stageA.sh BUILD_HEAD WORKERS RECEIPT RECEIPT_SHA256   (plan: W = 12; the manifest binds --chunks, not --workers)
# Re-run safe: a finalized job is skipped; an unfinished one resumes from its matching manifest and checkpoints.
set -u
H=$1; W=$2; RC=$3; RS=$4
R=$HOME/personal_projects/balatro_rl/jobs/round29; O=$R/out; mkdir -p $O; cd $R/run || exit 1
PY="env OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 $HOME/personal_projects/balatro_rl/.venvs/py-rust023/bin/python"
LD=notes/decisions/rust_port/round29/lists
st() { echo "$(date -u +%FT%TZ) $*" >> $O/stageA_status.txt; }
ac() { pmset -g batt | head -1 | grep -q "AC Power" || [ -e $O/PERMIT_BATTERY ]; }
[ "$(git rev-parse HEAD)" = "$H" ] || { st "FAILED job copy HEAD is not $H"; touch $O/stageA_FAILED; exit 1; }
[ -z "$(git status --porcelain --untracked-files=no)" ] || { st "FAILED job copy has tracked changes"; touch $O/stageA_FAILED; exit 1; }
[ "$(shasum -a 256 $RC | cut -d' ' -f1)" = "$RS" ] || { st "FAILED receipt sha256"; touch $O/stageA_FAILED; exit 1; }
run() {  # run NAME ARGS...: one panel job in its own process group, paused while not on AC
  local name=$1; shift
  [ -e $O/$name/finalized.json ] && { st "$name already finalized; skipped"; return 0; }   # safe re-run
  while ! ac; do [ -e $O/stageA_WAIT_AC ] || { st "WAIT_AC before $name: $(pmset -g batt | head -1)"; touch $O/stageA_WAIT_AC; }; sleep 300; done
  rm -f $O/stageA_WAIT_AC; st "$name start W=$W; $(pmset -g batt | head -1); $(uptime)"
  perl -e 'setpgrp(0,0); exec @ARGV' $PY scripts/rust_shop_panel.py "$@" > $O/$name.log 2>&1 &
  local pid=$! paused=0
  while kill -0 $pid 2>/dev/null; do
    sleep 300
    if ! ac && [ $paused = 0 ]; then kill -STOP -$pid; paused=1; touch $O/stageA_WAIT_AC; st "PAUSED $name (battery): $(pmset -g batt | head -1)"; fi
    if ac && [ $paused = 1 ]; then kill -CONT -$pid; paused=0; rm -f $O/stageA_WAIT_AC; st "RESUMED $name: $(pmset -g batt | head -1)"; fi
  done
  wait $pid; local rc=$?
  st "$name end rc=$rc"; [ $rc -eq 0 ] || { touch $O/stageA_FAILED; exit 1; }
  env PYTHONDONTWRITEBYTECODE=1 $HOME/personal_projects/balatro_rl/.venvs/py-rust023/bin/python scripts/finalize_panel.py \
    $O/$name --list "$LIST" >> $O/${name}_finalize.log 2>&1 || { st "FAILED finalize $name"; touch $O/stageA_FAILED; exit 1; }
  ( cd $O/$name && find . -type f | LC_ALL=C sort | while read -r f; do shasum -a 256 "$f"; done ) > $O/$name.sha256
  st "$name finalized; sha256 list $(wc -l < $O/$name.sha256) files"
}
A="shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2"
$PY scripts/machine.py >> $O/stageA_status.txt 2>&1
LIST=$LD/stageA_treatment.txt
run stageA_treatment --round29-production A --round29-head $H --round29-receipt $RC --round29-receipt-sha256 $RS \
  --lh-deal-list $LIST --list-sha256 ace8db0680423a44ea17191464049b70e644102b1b6b2a1e7faf45831d849892 \
  --arms LHF2RR78AOa4 --agents $A --workers $W --chunks 12 --out $O/stageA_treatment
LIST=$LD/stageA_rerun.txt
run stageA_rerun --round29-production A --round29-head $H --round29-receipt $RC --round29-receipt-sha256 $RS \
  --lh-deal-list $LIST --list-sha256 570f30a57e850676f27d78e5662af420ff9e30a55c80c2e36c07ad6edc119650 \
  --arms LH2RR78AOa4 --agents $A --workers $W --out $O/stageA_rerun
touch $O/stageA_DONE; st "Stage A games DONE"
