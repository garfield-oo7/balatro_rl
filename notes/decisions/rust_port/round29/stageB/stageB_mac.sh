#!/bin/bash
# Round 29 Stage B dispatcher, Mac side (round29_plan.md sections 8-10; amendment A1: every chunk is scheduled on the
# Mac). Run from its deployed copy jobs/round29/stageB/ (beside run/, which is the job copy at build head H and does not
# hold these files). The folder also holds sizing.json, chunks.tsv, control_lists/ and control_lists.sha256.
#
# Per 50-deal chunk Bkk (kk = schedule index 00-19, deals 980000 + 50 x kk):
#   1. the control job: LH2RR78AOa4, all three copies on control_lists/Bkk.txt (route B checks that shape);
#   2. finalize it (finalize_panel.py OUT --list), write out/Bkk_control.sha256, then out/Bkk_control_DONE;
#   3. wait for the Linux committer's out/Bkk_TOKEN (line 1: the treatment list sha256, or EMPTY; line 2: the
#      chunk-control receipt sha256). It writes the token only after lists-b passed and the list is pushed;
#   4. the treatment job (LHF2RR78AOa4 on out/Bkk_list.txt with the receipt out/Bkk_list.receipt.json), finalized the
#      same way, then out/Bkk_treatment_DONE. An EMPTY token launches no treatment job.
# Power gate (stageA.sh pattern, plan section 9): pmset before each launch; on battery the running job is paused
# (kill -STOP of its process group) and stageB_WAIT_AC written; resumed on AC or while PERMIT_BATTERY (the owner's yes)
# exists. PERMIT_BATTERY is removed when AC returns (the yes covers one battery spell). A job waits while another
# rust_shop_panel.py runs on the Mac.
# Re-run safe: a job with its _DONE marker is skipped; an out that already has results.json[.gz] is never relaunched
# (the panel resumes from ckpt/*.jsonl only, so a finalized out would replay); an unfinished out resumes from its
# pinned manifest and checkpoints. Each launch appends to out/<job>.log.
# Moved chunk: out/Bkk_MOVED (written by the operator before the reassignment record) skips an unstarted chunk; on a
# started chunk it is an error (a partial chunk keeps its machine).
# Stops: out/STOP_stageB (before each chunk and while waiting for a token). Without --all the dispatcher finishes at
# most one chunk that needs work and stops (FIRST_CHUNK_ONLY): the operator checks it, then reruns with --all.
# Markers: stageB_FAILED (remove it after the fix), stageB_WAIT_AC, stageB_STOPPED (clean stop), stageB_games_DONE.
# The Linux committer's failure arrives as out/linux_committer_FAILED (this volume ignores case: no STAGEB_* names here).
# Status lines give validity, counts and timing only (plan section 8: no interim looks).
#   usage: stageB_mac.sh [--all]
set -u
H=e1bb69cf9237f18d5076ab19dff3e8fbb542cb70
SIZING_SHA=1384bb0d84480a5f592f5949ab243623e58a43e143e90b5accc03d19c8a0ae0c
SCHED_SHA=41a14432df1703e1176b89dd603edaca124cbdbcf96283a7da3903818d61d7bc
CTRL_SHA=524c4eb1932e7457fb02638c7eee197bef982e3760105f1c62190af2afe8ceb6    # control_lists.sha256
W=12; CHUNKS_CONTROL=4; CHUNKS_TREAT=4; NCHUNK=20; FIRST=980000
CTRL=LH2RR78AOa4; TREAT=LHF2RR78AOa4; A="shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2"
SLEEP=${STAGEB_SLEEP:-60}
ALL=0; [ "${1:-}" = --all ] && ALL=1
D=$(cd "$(dirname "$0")" && pwd)
R=$HOME/personal_projects/balatro_rl/jobs/round29; O=$R/out; mkdir -p "$O"
PY0=$HOME/personal_projects/balatro_rl/.venvs/py-rust023/bin/python
PY="env OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 $PY0"
st() { echo "$(date -u +%FT%TZ) $*" >> "$O/stageB_status.txt"; }
fail() { st "FAILED $*"; touch "$O/stageB_FAILED"; exit 1; }
stop() { st "$*"; touch "$O/stageB_STOPPED"; exit 0; }
sha() { shasum -a 256 "$1" | cut -d' ' -f1; }
batt() { pmset -g batt | head -1; }
ac() {
  if batt | grep -q "AC Power"; then
    [ -e "$O/PERMIT_BATTERY" ] && { rm -f "$O/PERMIT_BATTERY"; st "AC back: PERMIT_BATTERY removed"; }
    return 0
  fi
  [ -e "$O/PERMIT_BATTERY" ]
}
busy() { pgrep -f 'scripts/rust_shop_panel.py' > /dev/null; }
started() { [ -e "$O/${1}_control" ] || [ -e "$O/${1}_control.log" ]; }

job() {  # job NAME LIST MOVED_MARKER ARGS...: one panel job, finalized with LIST; returns 3 when moved before launch
  local name=$1 list=$2 moved=$3; shift 3
  [ -e "$O/${name}_DONE" ] && return 0
  if [ -e "$O/$name/results.json" ] || [ -e "$O/$name/results.json.gz" ]; then
    st "$name: results present; no launch, finalize only"
  else
    while :; do
      if [ -n "$moved" ] && [ -e "$O/$moved" ] && [ ! -e "$O/$name" ]; then rm -f "$O/stageB_WAIT_AC"; return 3; fi
      if ! ac; then
        [ -e "$O/stageB_WAIT_AC" ] || { st "WAIT_AC before $name: $(batt)"; touch "$O/stageB_WAIT_AC"; }
      elif busy; then
        [ -e "$O/stageB_WAIT_BUSY" ] || { st "WAIT_BUSY before $name: another rust_shop_panel.py runs"; touch "$O/stageB_WAIT_BUSY"; }
      else
        break
      fi
      sleep "$SLEEP"
    done
    rm -f "$O/stageB_WAIT_AC" "$O/stageB_WAIT_BUSY"
    st "$name start W=$W; $(batt); $(uptime)"
    $PY scripts/machine.py >> "$O/stageB_status.txt" 2>&1
    echo "=== $(date -u +%FT%TZ) launch" >> "$O/$name.log"
    perl -e 'setpgrp(0,0); exec @ARGV' $PY scripts/rust_shop_panel.py "$@" >> "$O/$name.log" 2>&1 &
    local pid=$! paused=0
    while kill -0 $pid 2> /dev/null; do
      sleep "$SLEEP"
      if ! ac && [ $paused = 0 ]; then kill -STOP -$pid; paused=1; touch "$O/stageB_WAIT_AC"; st "PAUSED $name (battery): $(batt)"; fi
      if ac && [ $paused = 1 ]; then kill -CONT -$pid; paused=0; rm -f "$O/stageB_WAIT_AC"; st "RESUMED $name: $(batt)"; fi
    done
    wait $pid; local rc=$?
    st "$name end rc=$rc"
    [ $rc -eq 0 ] || fail "$name rc=$rc (see $name.log; rerun resumes it)"
  fi
  env PYTHONDONTWRITEBYTECODE=1 $PY0 scripts/finalize_panel.py "$O/$name" --list "$list" >> "$O/${name}_finalize.log" 2>&1 \
    || fail "finalize $name (see ${name}_finalize.log)"
  ( cd "$O/$name" && find . -type f | LC_ALL=C sort | while read -r f; do shasum -a 256 "$f"; done ) > "$O/$name.sha256.tmp" \
    && mv "$O/$name.sha256.tmp" "$O/$name.sha256" || fail "sha256 list $name"
  st "$name finalized; sha256 list $(wc -l < "$O/$name.sha256" | tr -d ' ') files"
  touch "$O/${name}_DONE"
}

cd "$R/run" || fail "no job copy $R/run"
[ -e "$O/stageB_FAILED" ] && { st "stageB_FAILED is present: fix the cause, remove it, rerun"; exit 1; }
rm -f "$O/stageB_STOPPED"
[ "$(git rev-parse HEAD)" = "$H" ] || fail "job copy HEAD $(git rev-parse HEAD) is not $H"
[ -z "$(git status --porcelain --untracked-files=no)" ] || fail "job copy has tracked changes"
[ "$(sha "$D/sizing.json")" = "$SIZING_SHA" ] || fail "sizing.json sha256 is not $SIZING_SHA"
[ "$(sha "$D/chunks.tsv")" = "$SCHED_SHA" ] || fail "chunks.tsv sha256 is not $SCHED_SHA"
[ "$(sha "$D/control_lists.sha256")" = "$CTRL_SHA" ] || fail "control_lists.sha256 is not $CTRL_SHA"
( cd "$D/control_lists" && shasum -a 256 -c --quiet ../control_lists.sha256 ) || fail "control list sha256 check"
command -v caffeinate > /dev/null && { caffeinate -i -w $$ & }
st "start: build head $H, W=$W, --chunks $CHUNKS_CONTROL (control) / $CHUNKS_TREAT (treatment), $([ $ALL = 1 ] && echo 'all chunks' || echo 'FIRST_CHUNK_ONLY')"
SZ="--round29-sizing $D/sizing.json --round29-sizing-sha256 $SIZING_SHA --round29-schedule $D/chunks.tsv --round29-schedule-sha256 $SCHED_SHA"
i=0
while [ $i -lt $NCHUNK ]; do
  K=B$(printf %02d $i); S=$((FIRST + 50 * i)); i=$((i + 1))
  [ -e "$O/${K}_treatment_DONE" ] && continue
  [ -e "$O/STOP_stageB" ] && stop "STOP_stageB before $K"
  if [ -e "$O/${K}_MOVED" ]; then
    started $K && fail "$K: MOVED marker on a started chunk (a partial chunk stays on the Mac; remove the marker)"
    st "$K: moved (${K}_MOVED), skipped on the Mac"; continue
  fi
  CL=$D/control_lists/$K.txt
  job ${K}_control "$CL" ${K}_MOVED --round29-production B --round29-head $H $SZ --lh-deal-list "$CL" \
    --list-sha256 "$(sha "$CL")" --arms $CTRL --agents $A --workers $W --chunks $CHUNKS_CONTROL --out "$O/${K}_control"
  [ $? -eq 3 ] && { st "$K: moved (${K}_MOVED) before its control started, skipped on the Mac"; continue; }
  T=$O/${K}_TOKEN
  [ -s "$T" ] || st "$K: waiting for ${K}_TOKEN"
  until [ -s "$T" ]; do
    [ -e "$O/STOP_stageB" ] && stop "STOP_stageB while waiting for ${K}_TOKEN"
    [ -e "$O/linux_committer_FAILED" ] && { st "linux_committer_FAILED (Linux STAGEB_FAILED) while waiting for ${K}_TOKEN"; exit 1; }
    sleep "$SLEEP"
  done
  L1=$(sed -n 1p "$T"); L2=$(sed -n 2p "$T")
  if [ "$L1" = EMPTY ]; then
    st "$K: token EMPTY (no listed pair), no treatment job"
    echo EMPTY > "$O/${K}_treatment_DONE"
  else
    [ "$(sha "$O/${K}_list.txt")" = "$L1" ] || fail "$K: ${K}_list.txt sha256 is not the token's"
    [ "$(sha "$O/${K}_list.receipt.json")" = "$L2" ] || fail "$K: ${K}_list.receipt.json sha256 is not the token's"
    st "$K: token OK, treatment list $(grep -c . "$O/${K}_list.txt") pairs"
    job ${K}_treatment "$O/${K}_list.txt" "" --round29-production B --round29-head $H $SZ \
      --round29-receipt "$O/${K}_list.receipt.json" --round29-receipt-sha256 "$L2" --lh-deal-list "$O/${K}_list.txt" \
      --list-sha256 "$L1" --arms $TREAT --agents $A --workers $W --chunks $CHUNKS_TREAT --out "$O/${K}_treatment"
  fi
  st "$K: games done on the Mac (the Linux chunk check counts it)"
  [ $ALL = 1 ] || stop "FIRST_CHUNK_ONLY: stopped after $K; check it, then rerun with --all"
done
n=0; i=0
while [ $i -lt $NCHUNK ]; do
  K=B$(printf %02d $i); i=$((i + 1))
  { [ -e "$O/${K}_treatment_DONE" ] || { [ -e "$O/${K}_MOVED" ] && ! started $K; }; } && n=$((n + 1))
done
[ $n -eq $NCHUNK ] || stop "end of the loop with $n of $NCHUNK chunks done or moved"
touch "$O/stageB_games_DONE"; st "Stage B games DONE on the Mac ($NCHUNK chunks done or moved)"
