#!/bin/bash
# Round 30 Stage A (round30_plan.md 7.2-7.5) on the Mac only, run head H, after the PASS smoke receipt: the treatment
# LHF2RR78DCAOa4 on lists/stageA_treatment.txt (533 games), the skip check LHF2RR78DCAOa4 on lists/stageA_skip.txt
# (30), then the control rerun LHF2RR78AOa4 on lists/stageA_rerun.txt (36). Round 29's stageA.sh pattern: pmset before
# each job; on battery the running job is paused (kill -STOP of its process group) and WAIT_AC written, resumed on AC
# or while PERMIT_BATTERY (owner yes) exists. Each job gets its own empty BALATRO_CRASH_DIR (jobs/round30/crash/<job>).
# Timing for round30_check stage-a: stageA_timing.txt gets one line per job (start, end, paused seconds); wall seconds
# = last end - first start, active hours = (wall - paused) / 3600. S3: past 4 active hours the script stops where it
# is (STOP_S3 marker) and Stage A is reported incomplete.
#   usage: stageA.sh BUILD_HEAD WORKERS RECEIPT RECEIPT_SHA256   (plan: W = 12; round30_check's wall factor uses 12)
# Re-run safe: a finalized job is skipped; an unfinished one resumes from its matching manifest and checkpoints.
set -u
H=$1; W=$2; RC=$3; RS=$4
R=$HOME/personal_projects/balatro_rl/jobs/round30; O=$R/out; mkdir -p $O; cd $R/run || exit 1
PY0=$HOME/personal_projects/balatro_rl/.venvs/py-rust023/bin/python
LD=notes/decisions/rust_port/round30/lists
S3_SECONDS=14400
st() { echo "$(date -u +%FT%TZ) $*" >> $O/stageA_status.txt; }
ac() { pmset -g batt | head -1 | grep -q "AC Power" || [ -e $O/PERMIT_BATTERY ]; }
die() { st "FAILED $*"; touch $O/stageA_FAILED; exit 1; }
[ "$(git rev-parse HEAD)" = "$H" ] || die "job copy HEAD is not $H"
[ -z "$(git status --porcelain --untracked-files=no)" ] || die "job copy has tracked changes"
[ "$(shasum -a 256 $RC | cut -d' ' -f1)" = "$RS" ] || die "receipt sha256"
active_used() {  # active seconds used by the finished jobs so far
  [ -e $O/stageA_timing.txt ] || { echo 0; return; }
  awk '{s += $3 - $2 - $4} END {print s + 0}' $O/stageA_timing.txt
}
run() {  # run NAME LIST LIST_SHA256 ARM: one panel job in its own process group, paused while not on AC
  local name=$1 list=$2 lsha=$3 arm=$4
  [ -e $O/$name/finalized.json ] && { st "$name already finalized; skipped"; return 0; }
  local used; used=$(active_used)
  [ "$used" -lt $S3_SECONDS ] || { st "STOP_S3 before $name: active seconds $used"; touch $O/stageA_STOP_S3; exit 3; }
  while ! ac; do [ -e $O/stageA_WAIT_AC ] || { st "WAIT_AC before $name: $(pmset -g batt | head -1)"; touch $O/stageA_WAIT_AC; }; sleep 300; done
  rm -f $O/stageA_WAIT_AC
  local cd=$R/crash/$name; mkdir -p $cd
  st "$name start W=$W; crash_dir=$cd; $(pmset -g batt | head -1); $(uptime)"
  local t0 paused=0 ps=0 p0=0; t0=$(date +%s)
  perl -e 'setpgrp(0,0); exec @ARGV' env OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 BALATRO_CRASH_DIR=$cd \
    $PY0 scripts/rust_shop_panel.py --round30-production A --round30-head $H \
    --round30-receipt $RC --round30-receipt-sha256 $RS --lh-deal-list $LD/$list --list-sha256 $lsha \
    --arms $arm --agents shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2 --workers $W --chunks 12 --out $O/$name \
    > $O/$name.log 2>&1 &
  local pid=$!
  while kill -0 $pid 2>/dev/null; do
    sleep 60
    if ! ac && [ $paused = 0 ]; then kill -STOP -$pid; paused=1; p0=$(date +%s); touch $O/stageA_WAIT_AC; st "PAUSED $name (battery): $(pmset -g batt | head -1)"; fi
    if ac && [ $paused = 1 ]; then kill -CONT -$pid; paused=0; ps=$((ps + $(date +%s) - p0)); rm -f $O/stageA_WAIT_AC; st "RESUMED $name: $(pmset -g batt | head -1)"; fi
    if [ $paused = 0 ] && [ $(( used + $(date +%s) - t0 - ps )) -ge $S3_SECONDS ]; then
      [ -e $O/stageA_STOP_S3 ] || { kill -TERM -$pid; st "STOP_S3 during $name: 4 active hours reached"; touch $O/stageA_STOP_S3; }
    fi
  done
  wait $pid; local rc=$? t1; t1=$(date +%s)
  echo "$name $t0 $t1 $ps" >> $O/stageA_timing.txt   # name, start, end (epoch seconds), paused seconds
  st "$name end rc=$rc wall=$((t1 - t0)) paused=$ps crash_files=$(ls -A $cd | wc -l | tr -d ' ')"
  [ -e $O/stageA_STOP_S3 ] && exit 3
  [ $rc -eq 0 ] || die "$name rc=$rc"
  env PYTHONDONTWRITEBYTECODE=1 $PY0 scripts/finalize_panel.py $O/$name --list $LD/$list >> $O/${name}_finalize.log 2>&1 \
    || die "finalize $name"
  ( cd $O/$name && find . -type f | LC_ALL=C sort | while read -r f; do shasum -a 256 "$f"; done ) > $O/$name.sha256
  st "$name finalized; sha256 list $(wc -l < $O/$name.sha256 | tr -d ' ') files"
}
$PY0 scripts/machine.py >> $O/stageA_status.txt 2>&1
run stageA_treatment stageA_treatment.txt 1c30da66742507ce80c5b45010114e635f53862132adf856bdba253f9eba029d LHF2RR78DCAOa4
run stageA_skip stageA_skip.txt fcf42423b8677607d632d03434560da560314133ec944e103292e3e072b8cf6a LHF2RR78DCAOa4
run stageA_rerun stageA_rerun.txt 1c0ee68cc1fc2cac84baedcf4b21b36da1afa7eeb5e718bb2b437b9c60f4f258 LHF2RR78AOa4
awk 'NR == 1 {a = $2} {b = $3; p += $4} END {printf "wall_seconds %d active_hours %.4f\n", b - a, (b - a - p) / 3600}' \
  $O/stageA_timing.txt > $O/stageA_wall.txt
st "Stage A games DONE: $(cat $O/stageA_wall.txt)"
touch $O/stageA_DONE
