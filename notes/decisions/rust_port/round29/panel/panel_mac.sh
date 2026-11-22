#!/bin/bash
# Round 29 descriptive panel (round29_plan.md section 8 route HELPS, section 10 row 100000-100299), Mac only:
# LHF2RR78AOa4 x shop13c_s{1,2,3}+ov2 on deals 100000-100299 (900 games), from the job copy jobs/round29/run at build
# head H. Run from its deployed copy jobs/round29/panel/ (beside run/, which does not hold this file). That folder
# also holds readoutB.json and readoutB.receipt.json (the Stage B HELPS readout and its receipt).
#
# Steps: checks (HEAD, clean tree, readout and receipt sha256) -> the panel job (W=12, --chunks 12) -> finalize_panel.py
# OUT (results.json.gz; the panel check and the export both read these bytes) -> out/panel_LHF2RR78AOa4.sha256 ->
# out/panel_DONE. LHF_H2_CHECK is unset: the panel route refuses it (only the smoke takes it).
# Power gate (stageB_mac.sh pattern, plan section 9): it waits on battery before the launch, and pauses a running job
# (kill -STOP of its process group) on battery. The marker is panel_WAIT_AC. It resumes on AC, or while PERMIT_BATTERY
# (the owner's yes) exists. PERMIT_BATTERY is removed when AC returns. The launch waits while another
# rust_shop_panel.py runs on the Mac.
# Re-run safe: panel_DONE -> nothing to do. An out with results.json[.gz] is never relaunched (the panel resumes from
# ckpt/*.jsonl only), it is finalized only. An unfinished out resumes from its pinned manifest and checkpoints.
# Markers: panel_FAILED (remove it after the fix, then rerun), panel_WAIT_AC, panel_WAIT_BUSY, panel_DONE.
# Status lines (out/panel_status.txt) give counts and timing only.
#   usage: panel_mac.sh
set -u
H=e1bb69cf9237f18d5076ab19dff3e8fbb542cb70
V_SHA=d99bef1c4e95df8baaf93343b2233f1ddc2964935b025fd83351fcff89ba7e8f    # stageB/readoutB.json (verdict HELPS)
RC_SHA=d6ac05f9af802ea1a902eb166829d075055fbaf7d8abdd16f4f35759a063808f   # stageB/readoutB.receipt.json (gate helps)
W=12; CHUNKS=12; ARM=LHF2RR78AOa4; A="shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2"; GAMES=900
SLEEP=${PANEL_SLEEP:-300}
D=$(cd "$(dirname "$0")" && pwd)
R=$HOME/personal_projects/balatro_rl/jobs/round29; O=$R/out; NAME=panel_$ARM; OUT=$O/$NAME
mkdir -p "$O"
PY0=$HOME/personal_projects/balatro_rl/.venvs/py-rust023/bin/python
PY="env OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 $PY0"
st() { echo "$(date -u +%FT%TZ) $*" >> "$O/panel_status.txt"; }
fail() { st "FAILED $*"; touch "$O/panel_FAILED"; exit 1; }
sha() { shasum -a 256 "$1" | cut -d' ' -f1; }
batt() { pmset -g batt | head -1; }
ac() {
  if batt | grep -q "AC Power"; then
    [ -e "$O/PERMIT_BATTERY" ] && { rm -f "$O/PERMIT_BATTERY"; st "AC back: PERMIT_BATTERY removed"; }
    return 0
  fi
  [ -e "$O/PERMIT_BATTERY" ]
}
busy() { pgrep -f '[r]ust_shop_panel\.py' > /dev/null; }   # [r]: never matches a command line that quotes the pattern
games() { cat "$OUT"/ckpt/*.jsonl 2> /dev/null | grep -c .; }

[ -e "$O/panel_DONE" ] && { st "panel_DONE present: nothing to do"; exit 0; }
[ -e "$O/panel_FAILED" ] && { st "panel_FAILED is present: fix the cause, remove it, rerun"; exit 1; }
cd "$R/run" || fail "no job copy $R/run"
[ "$(git rev-parse HEAD)" = "$H" ] || fail "job copy HEAD $(git rev-parse HEAD) is not $H"
[ -z "$(git status --porcelain --untracked-files=no)" ] || fail "job copy has tracked changes"
[ "$(sha "$D/readoutB.json")" = "$V_SHA" ] || fail "readoutB.json sha256 is not $V_SHA"
[ "$(sha "$D/readoutB.receipt.json")" = "$RC_SHA" ] || fail "readoutB.receipt.json sha256 is not $RC_SHA"
[ -n "${LHF_H2_CHECK:-}" ] && st "LHF_H2_CHECK was set; unset (the smoke takes it, the panel refuses it)"
unset LHF_H2_CHECK
command -v caffeinate > /dev/null && { caffeinate -i -w $$ & }

if [ -e "$OUT/results.json" ] || [ -e "$OUT/results.json.gz" ]; then
  st "$NAME: results present; no launch, finalize only"
else
  while :; do
    if ! ac; then
      [ -e "$O/panel_WAIT_AC" ] || { st "WAIT_AC before $NAME: $(batt)"; touch "$O/panel_WAIT_AC"; }
    elif busy; then
      [ -e "$O/panel_WAIT_BUSY" ] || { st "WAIT_BUSY before $NAME: another rust_shop_panel.py runs"; touch "$O/panel_WAIT_BUSY"; }
    else
      break
    fi
    sleep "$SLEEP"
  done
  rm -f "$O/panel_WAIT_AC" "$O/panel_WAIT_BUSY"
  T0=$(date +%s)
  st "$NAME start: build head $H, W=$W, --chunks $CHUNKS, $(games) of $GAMES games checkpointed; $(batt); $(uptime)"
  $PY scripts/machine.py >> "$O/panel_status.txt" 2>&1
  echo "=== $(date -u +%FT%TZ) launch" >> "$O/$NAME.log"
  perl -e 'setpgrp(0,0); exec @ARGV' $PY scripts/rust_shop_panel.py --round29-head $H \
    --round29-verdict "$D/readoutB.json" --round29-verdict-sha256 $V_SHA \
    --round29-receipt "$D/readoutB.receipt.json" --round29-receipt-sha256 $RC_SHA \
    --arms $ARM --agents $A --seeds 300 --seed-offset 100000 --workers $W --chunks $CHUNKS --out "$OUT" \
    >> "$O/$NAME.log" 2>&1 &
  pid=$! paused=0
  while kill -0 $pid 2> /dev/null; do
    sleep "$SLEEP"
    if ! ac && [ $paused = 0 ]; then
      kill -STOP -$pid; paused=1; touch "$O/panel_WAIT_AC"; st "PAUSED $NAME (battery), $(games) of $GAMES games: $(batt)"
    fi
    if ac && [ $paused = 1 ]; then
      kill -CONT -$pid; paused=0; rm -f "$O/panel_WAIT_AC"; st "RESUMED $NAME: $(batt)"
    fi
  done
  wait $pid; rc=$?
  st "$NAME end rc=$rc after $(( ($(date +%s) - T0) / 60 )) min, $(games) of $GAMES games checkpointed"
  [ $rc -eq 0 ] || fail "$NAME rc=$rc (see $NAME.log; remove panel_FAILED and rerun to resume)"
fi
$PY scripts/finalize_panel.py "$OUT" >> "$O/${NAME}_finalize.log" 2>&1 || fail "finalize $NAME (see ${NAME}_finalize.log)"
[ -e "$OUT/results.json.gz" ] && [ ! -e "$OUT/results.json" ] && [ -e "$OUT/finalized.json" ] && \
  [ -z "$(ls "$OUT"/ckpt/*.jsonl 2> /dev/null)" ] || fail "$NAME is not in the finalized form (results.json.gz only)"
( cd "$OUT" && find . -type f | LC_ALL=C sort | while read -r f; do shasum -a 256 "$f"; done ) > "$O/$NAME.sha256.tmp" \
  && mv "$O/$NAME.sha256.tmp" "$O/$NAME.sha256" || fail "sha256 list $NAME"
st "$NAME finalized; sha256 list $(wc -l < "$O/$NAME.sha256" | tr -d ' ') files"
touch "$O/panel_DONE"; st "panel DONE"
