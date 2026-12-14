#!/bin/bash
# Ablation A2 supervisor for one night, run under launchd (install_night.sh), never from an agent's shell (13 Dec:
# copies started from an agent session were killed three times). Usage: supervisor_v3a2.sh YYYY-MM-DD, the SGT date on
# which the approved night starts; it refuses any other night. Waits for 23:00 SGT, then every 60 s:
# - a copy with no run folder starts fresh; a copy that is gone without final.zip resumes from its newest checkpoint
#   (zip sha256 = its artifacts.jsonl line, .resume.pkl present). At most 4 launches per copy per night. Never after a
#   Traceback in the copy's newest log, never after the guard STOPPED, never from 07:30 to 23:00 SGT;
# - keeps the guard and the RSS sampler running while a copy runs; writes gate A6 10 minutes after the first launch;
# - kills any copy still running from 07:50 to 23:00 SGT (each copy's --stop-at 07:40 should have ended it).
# When all three copies have final.zip: the V3_DEV evaluation, the A2 curve points, then the evaluator check on
# v3.0's finals (200 deals). Always exits 0.
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"
NIGHT=$1; SLEEP=${SLEEP:-60}
cd "$J/run" || exit 0; mkdir -p logs
W=logs/supervisor.log
log() { echo "$(date -u -r "$(now)" +%FT%TZ) $*" >> $W; }
alive() { pgrep -f "run-name ${RUN}_s$1( |$)" >/dev/null; }
any_alive() { pgrep -f "run-name ${RUN}_[s]" >/dev/null; }
pgids() { for p in $(pgrep -f "run-name ${RUN}_[s]"); do ps -o pgid= -p $p; done | tr -d ' ' | sort -u; }
batt() { pmset -g batt | head -1; }

opens=$(TZ=Asia/Singapore date -j -f "%Y-%m-%d %H%M%S" "$NIGHT ${OPEN}00" +%s 2>/dev/null) || { echo "usage: $0 YYYY-MM-DD" >> $W; exit 0; }
ends=$(TZ=Asia/Singapore date -j -v+1d -f "%Y-%m-%d %H%M%S" "$NIGHT ${NO_START}00" +%s)
log "supervisor start pid $$ night $NIGHT (opens $(date -u -r $opens +%FT%TZ)) $(batt)"
[ "$(now)" -lt $((opens - 43200)) ] || [ "$(now)" -ge $ends ] && { log "not the night of $NIGHT: exit"; exit 0; }
until [ "$(now)" -ge $opens ]; do sleep $SLEEP; done

launch() {   # launch K [--resume ZIP]: one copy in its own process group, TZ=Asia/Singapore so --stop-at means SGT
  local K=$1; shift
  local lg=logs/${RUN}_s$K.$(TZ=Asia/Singapore date -r "$(now)" +%m%d_%H%M%S).log
  nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i env TZ=Asia/Singapore $TRAIN $(recipe_args $K) "$@" \
    > $lg 2>&1 < /dev/null &
  n[$K]=$((n[$K]+1)); first=${first:-$(now)}
  log "s$K: launch ${n[$K]} ${*:-fresh} pid $! log $lg ($(batt))"
}
resume() {
  local K=$1 d=$R/${RUN}_s$1 z zip want have
  z=$(ls $d/ckpt/ppo_*_steps.zip 2>/dev/null | sed 's/.*ppo_\([0-9]*\)_steps.zip/\1/' | sort -n | tail -1)
  [ -n "$z" ] || { log "s$K: run folder without a checkpoint; not restarted"; n[$K]=99; return; }
  zip=$d/ckpt/ppo_${z}_steps.zip
  [ -f $d/ckpt/ppo_${z}_steps.resume.pkl ] || { log "s$K: no resume bundle for $z; not resumed"; n[$K]=99; return; }
  want=$(grep "\"file\": \"ckpt/ppo_${z}_steps.zip\"" $d/artifacts.jsonl | tail -1 | sed 's/.*"sha256": "\([0-9a-f]*\)".*/\1/')
  have=$(shasum -a 256 $zip | cut -d" " -f1)
  [ -n "$want" ] && [ "$want" = "$have" ] || { log "s$K: sha mismatch ($want vs $have); not resumed"; n[$K]=99; return; }
  launch $K --resume $zip
  log "s$K: resumed from $zip sha256 $have"
}

declare -a n=(0 0 0 0); gated=""
while :; do
  grep -q "^STOPPED" logs/guard.status 2>/dev/null && { log "guard STOPPED: exit, no launch and no evaluation"; exit 0; }
  if past_backstop; then for g in $(pgids); do log "backstop kill pgid $g"; kill -TERM -- -$g; done; fi
  done=0; pending=0
  for K in $SEEDS; do
    [ -f $R/${RUN}_s$K/final.zip ] && { done=$((done+1)); continue; }
    alive $K && continue
    [ ${n[$K]} -ge 4 ] && continue
    pending=$((pending+1))
    startable || continue
    lg=$(ls -t logs/${RUN}_s$K.*.log 2>/dev/null | head -1)
    if [ -n "$lg" ] && grep -q Traceback $lg; then log "s$K: Traceback in $lg; not restarted"; n[$K]=99; continue; fi
    if [ -d $R/${RUN}_s$K ]; then resume $K; else launch $K; fi
  done
  [ $done = 3 ] && break
  if any_alive; then
    pgrep -f "bash guard_v3a2.sh" >/dev/null || { (cd "$here" && nohup bash guard_v3a2.sh > /dev/null 2>&1 < /dev/null &); log "guard started"; }
    pgrep -f "bash rss_sampler.sh" >/dev/null || { (cd "$here" && nohup bash rss_sampler.sh > /dev/null 2>&1 < /dev/null &); log "sampler started"; }
    [ -z "$gated" ] && [ -z "$DRY" ] && [ "$(now)" -ge $((first + 600)) ] && { gated=1; (bash "$here/gate_a6.sh" > logs/gate_a6.$(date -u +%m%dT%H%M).txt 2>&1 &); log "gate A6 written"; }
  else
    startable || { log "outside the window, nothing running: exit without evaluation"; exit 0; }
    [ $pending = 0 ] && { log "no copy left to launch ($done of 3 final): exit without evaluation"; exit 0; }
  fi
  sleep $SLEEP
done

startable || { log "all three final.zip, but outside the window: evaluation left for the next night"; exit 0; }
log "all three final.zip; V3_DEV evaluation ($(batt))"
echo "EVAL START $(date -u +%FT%TZ) $(batt)" > logs/eval.status
$EVAL --models $R/${RUN}_s{1,2,3}/final.zip --block V3_DEV --n 1000 --out eval/${RUN}_30M_dev \
  --workers 12 --chunks 12 > logs/${RUN}_30M_dev_eval.log 2>&1
echo "EVAL EXIT $? $(date -u +%FT%TZ)" >> logs/eval.status
log "curves"
pick() { ls $1/ckpt/ppo_*_steps.zip | sed -E 's/.*ppo_([0-9]+)_steps.zip/\1/' | sort -n | awk -v m=$2 '$1>=m{print; exit}'; }
for m in 5000000 10000000 15000000 20000000 25000000 final; do
  startable || { log "curves: window closing, stop before $m"; break; }
  models=(); tag=$m
  for K in $SEEDS; do
    d=$R/${RUN}_s$K
    if [ $m = final ]; then f=$d/final.zip; else s=$(pick $d $m); f=$d/ckpt/ppo_${s}_steps.zip; tag=$s; fi
    [ -f "$f" ] && models+=("$f")
  done
  [ ${#models[@]} = 3 ] || { log "curves: skip $m, ${#models[@]} of 3 models"; continue; }
  $EVAL --models "${models[@]}" --block V3_DEV --n 200 --out eval/curves/${RUN}_${tag}_dev200 \
    --workers 12 --chunks 12 > logs/curve_${RUN}_${tag}.log 2>&1
  log "curve $tag exit $?"
done
if startable; then   # A2's evaluator must reproduce v3.0's 13 Dec final curve point (eval/curves/v3_0_final_dev200 in jobs/v3a)
  $EVAL --models $V30_FINALS --block V3_DEV --n 200 --out eval/check_v3_0_final_dev200 --workers 12 --chunks 12 \
    > logs/check_v3_0_final.log 2>&1
  log "evaluator check exit $?"
fi
log "supervisor done"
exit 0
