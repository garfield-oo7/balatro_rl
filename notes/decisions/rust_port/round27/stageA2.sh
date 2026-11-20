#!/bin/bash
# Round 27 Stage A, part 2 (replaces stageA.sh after the treatment job finished): the control rerun only. Owner
# 20 Nov ~14:35 SGT: Stage B on the Mac only, so the Mac half of the identity check is not run. Power gate: pmset before each job; on battery the running job is paused
# (kill -STOP of its process group) and WAIT_AC written, resumed on AC or while PERMIT_BATTERY (owner yes) exists.
H=2342c2b9f3bdd293b2734e12015aa1ec6eb0c200
R=$HOME/personal_projects/balatro_rl/jobs/round27; O=$R/out; cd $R/run || exit 1
PY="env OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 $HOME/personal_projects/balatro_rl/.venvs/py-rust023/bin/python"
st() { echo "$(date -u +%FT%TZ) $*" >> $O/stageA_status.txt; }
ac() { pmset -g batt | head -1 | grep -q "AC Power" || [ -e $O/PERMIT_BATTERY ]; }
run() {  # run NAME ARGS...: one panel job in its own process group, paused while not on AC
  local name=$1; shift
  while ! ac; do [ -e $O/stageA_WAIT_AC ] || { st "WAIT_AC before $name: $(pmset -g batt | head -1)"; touch $O/stageA_WAIT_AC; }; sleep 300; done
  rm -f $O/stageA_WAIT_AC; st "$name start; $(pmset -g batt | head -1)"
  perl -e 'setpgrp(0,0); exec @ARGV' $PY scripts/rust_shop_panel.py "$@" > $O/$name.log 2>&1 &
  local pid=$! paused=0
  while kill -0 $pid 2>/dev/null; do
    sleep 300
    if ! ac && [ $paused = 0 ]; then kill -STOP -$pid; paused=1; touch $O/stageA_WAIT_AC; st "PAUSED $name (battery): $(pmset -g batt | head -1)"; fi
    if ac && [ $paused = 1 ]; then kill -CONT -$pid; paused=0; rm -f $O/stageA_WAIT_AC; st "RESUMED $name: $(pmset -g batt | head -1)"; fi
  done
  wait $pid; local rc=$?
  st "$name end rc=$rc"; [ $rc -eq 0 ] || { touch $O/stageA_FAILED; exit 1; }
}
A="shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2"
$PY scripts/machine.py >> $O/stageA_status.txt 2>&1
[ -d $O/stageA_rerun ] && F2="" || F2="--fresh"
run stageA_rerun --agents $A --arms LH2RRAOa4 --round27-production A --lh-deal-list $O/stageA_rerun.txt \
  --list-sha256 586a2883d6757550d4f5311d96e2154c71919433dd68f58ad0cd729835f9beb3 --workers 12 \
  --out $O/stageA_rerun --round27-head $H $F2
touch $O/stageA_DONE; st "Stage A games DONE (identity check cancelled by the owner)"
