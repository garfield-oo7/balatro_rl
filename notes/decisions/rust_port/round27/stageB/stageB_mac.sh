#!/bin/bash
# Round 27 Stage B dispatcher, Mac side (round27_plan.md sections 5-6; schedule notes/decisions/rust_port/round27/stageB/chunks.tsv).
# Per 50-deal chunk Bk: the control job (LH2RRAOa4, 3 copies), then wait for the token the Linux committer writes after it
# has validated the control, derived and committed the list (out/Bk_TOKEN: the list sha256, or EMPTY), then the treatment
# job (LH2RR78AOa4 on out/Bk_list.txt). Power gate: pmset before each job; a running job is paused (kill -STOP of its
# process group) when not on AC and no valid PERMIT_BATTERY (line 1: expiry epoch); the permit is removed on return to AC.
# Resumable: a job with its DONE marker is skipped; an existing out resumes (strict manifest at build head H).
H=2342c2b9f3bdd293b2734e12015aa1ec6eb0c200
R=$HOME/personal_projects/balatro_rl/jobs/round27; O=$R/out; cd $R/run || exit 1
PY="env OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 $HOME/personal_projects/balatro_rl/.venvs/py-rust023/bin/python"
A="shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2"
st() { echo "$(date -u +%FT%TZ) $*" >> $O/stageB_status.txt; }
onac() { pmset -g batt | head -1 | grep -q "AC Power"; }
ac() {
  if onac; then [ -e $O/PERMIT_BATTERY ] && { rm -f $O/PERMIT_BATTERY; st "AC back: PERMIT_BATTERY removed"; }; return 0; fi
  [ -e $O/PERMIT_BATTERY ] && [ "$(date +%s)" -lt "$(head -1 $O/PERMIT_BATTERY)" ]
}
run() {  # run NAME ARGS...: one panel job in its own process group, paused while ac() fails
  local name=$1; shift
  while ! ac; do [ -e $O/stageB_WAIT_AC ] || { st "WAIT_AC before $name: $(pmset -g batt | head -1)"; touch $O/stageB_WAIT_AC; }; sleep 60; done
  rm -f $O/stageB_WAIT_AC; st "$name start; $(pmset -g batt | head -1)"
  perl -e 'setpgrp(0,0); exec @ARGV' $PY scripts/rust_shop_panel.py "$@" > $O/$name.log 2>&1 &
  local pid=$! paused=0
  while kill -0 $pid 2>/dev/null; do
    sleep 60
    if ! ac && [ $paused = 0 ]; then kill -STOP -$pid; paused=1; touch $O/stageB_WAIT_AC; st "PAUSED $name: $(pmset -g batt | head -1)"; fi
    if ac && [ $paused = 1 ]; then kill -CONT -$pid; paused=0; rm -f $O/stageB_WAIT_AC; st "RESUMED $name: $(pmset -g batt | head -1)"; fi
  done
  wait $pid; local rc=$?
  st "$name end rc=$rc"; [ $rc -eq 0 ] || { touch $O/stageB_FAILED; exit 1; }
  touch $O/${name}_DONE
}
fresh() { [ -d "$1" ] || echo --fresh; }
$PY scripts/machine.py >> $O/stageB_status.txt 2>&1
for k in $(seq 1 12); do
  K=$(printf B%02d $k); S=$((966000 + (k - 1) * 50))
  [ -e $O/${K}_treatment_DONE ] && continue
  [ -e $O/${K}_control_DONE ] || run ${K}_control --agents $A --arms LH2RRAOa4 --round27-production B --seed-offset $S \
      --seeds 50 --workers 12 --chunks 4 --out $O/${K}_control --round27-head $H $(fresh $O/${K}_control)
  until [ -s $O/${K}_TOKEN ]; do [ -e $O/STOP_stageB ] && { st "STOP_stageB while waiting for ${K}_TOKEN"; exit 0; }; sleep 30; done
  T=$(head -1 $O/${K}_TOKEN)
  if [ "$T" = EMPTY ]; then st "$K: list empty for all copies, no treatment job"; touch $O/${K}_treatment_DONE; continue; fi
  [ "$(shasum -a 256 $O/${K}_list.txt | cut -d' ' -f1)" = "$T" ] || { st "$K: list sha256 is not the token"; touch $O/stageB_FAILED; exit 1; }
  run ${K}_treatment --agents $A --arms LH2RR78AOa4 --round27-production B --lh-deal-list $O/${K}_list.txt \
      --list-sha256 $T --workers 12 --chunks 4 --out $O/${K}_treatment --round27-head $H $(fresh $O/${K}_treatment)
  [ -e $O/STOP_stageB ] && { st "STOP_stageB after $K"; exit 0; }
done
touch $O/stageB_games_DONE; st "Stage B games DONE"
