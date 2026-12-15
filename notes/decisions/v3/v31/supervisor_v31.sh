#!/bin/bash
# v3.1 supervisor (A2's supervisor in ../ablation_a2/ with env.sh's continuous-run times), run under launchd inside caffeinate -i
# (install_run.sh), never from an agent's shell (13 Dec: copies started from an agent session were killed three times).
# Usage: supervisor_v31.sh YYYY-MM-DD [HHMM]: the SGT date and opening time (default: now). No nightly stop (owner,
# 14 Dec): nothing starts later than OUTER_DAYS after the opening, and the backstop is 20 minutes after that.
# Every 60 s from the opening:
# - launches only on AC power and never after a guard stop (logs/guard.STOPPED, checked again just before each launch);
# - a copy with no run folder starts fresh; a copy that is gone without a verified final.zip resumes from its newest
#   checkpoint whose zip and .resume.pkl both match their artifacts.jsonl lines (an older one if the newest save was
#   cut); a run folder with no verified checkpoint is renamed *_dead_<time> and the copy starts fresh. At most 4
#   launches per copy; never after a Traceback in the copy's newest log;
# - keeps its own guard and RSS sampler running while a copy runs; writes the speed gate 10 minutes after the first launch.
# When all three copies have a final.zip that matches its ledger line and no copy runs: the V3_DEV evaluation, then
# the curve points, each in its own process group. Always exits 0.
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"
NIGHT=$1; OPEN_AT=${2:-}; SLEEP=${SLEEP:-60}
cd "$J/run" || exit 0; mkdir -p logs
W=logs/supervisor.log; STOPPED=logs/guard.STOPPED
log() { echo "$(date -u -r "$(now)" +%FT%TZ) $*" >> $W; }
alive() { pgrep -f "run-name ${RUN}_s$1( |$)" >/dev/null; }
any_alive() { pgrep -f "$COPY" >/dev/null; }
me=$(ps -o pgid= -p $$ | tr -d ' ')
pgids() { for p in $(pgrep -f "$1"); do ps -o pgid= -p $p; done | tr -d ' ' | sort -u | grep -vx "$me"; }
batt() { pmset -g batt | grep -m1 drawing; }
sha() { shasum -a 256 "$1" | cut -d" " -f1; }
ledger() { grep "\"file\": \"$2\"" "$1/artifacts.jsonl" 2>/dev/null | tail -1 | sed 's/.*"sha256": "\([0-9a-f]*\)".*/\1/'; }
verified() { local w; w=$(ledger "$1" "$2"); [ -n "$w" ] && [ -f "$1/$2" ] && [ "$w" = "$(sha "$1/$2")" ]; }
final_ok() { verified $R/${RUN}_s$1 final.zip && ! alive $1; }
stop_all() { for g in $(pgids "$COPY"); do log "$1: SIGTERM pgid $g"; kill -TERM -- -$g; done; }

night_times "$NIGHT" $OPEN_AT || { echo "usage: $0 YYYY-MM-DD [HHMM]" >> $W; exit 0; }
[ -z "$DRY" ] && caffeinate -i -w $$ &
log "supervisor start pid $$ night $NIGHT (opens $(date -u -r $opens +%FT%TZ)) $(batt)"
{ [ "$(now)" -lt $install_from ] || [ "$(now)" -ge $last_start ]; } && { log "outside the run's bounds for $NIGHT: exit"; exit 0; }
until [ "$(now)" -ge $opens ]; do sleep $SLEEP; done
startable() { [ "$(now)" -ge $opens ] && [ "$(now)" -lt $last_start ]; }

launch() {   # launch K [--resume ZIP]: one copy in its own process group, TZ=Asia/Singapore so --stop-at means SGT
  local K=$1; shift
  { [ -f $STOPPED ] || ! startable || ! on_ac; } && { log "s$K: launch refused (guard stop, window or battery)"; return 1; }
  n[$K]=$((n[$K]+1))
  local lg=logs/${RUN}_s$K.$(TZ=Asia/Singapore date -r "$(now)" +%m%d_%H%M%S).n${n[$K]}.log
  nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i env TZ=Asia/Singapore $TRAIN $(recipe_args $K) "$@" \
    > $lg 2>&1 < /dev/null &
  first=${first:-$(now)}
  log "s$K: launch ${n[$K]} ${*:-fresh} pid $! log $lg ($(batt))"
}
restart() {   # a copy that is gone without a verified final: newest verified bundle, else a fresh start
  local K=$1 d=$R/${RUN}_s$1 z
  for z in $(ls $d/ckpt/ppo_*_steps.zip 2>/dev/null | sed 's/.*ppo_\([0-9]*\)_steps.zip/\1/' | sort -rn); do
    if verified $d ckpt/ppo_${z}_steps.zip && verified $d ckpt/ppo_${z}_steps.resume.pkl; then
      launch $K --resume $d/ckpt/ppo_${z}_steps.zip && log "s$K: resumed from step $z (zip sha256 $(sha $d/ckpt/ppo_${z}_steps.zip))"
      return
    fi
    log "s$K: checkpoint $z not verified against artifacts.jsonl (save cut?); trying an older one"
  done
  local dead=${d}_dead_$(TZ=Asia/Singapore date -r "$(now)" +%m%d_%H%M%S)
  mv $d $dead && log "s$K: no verified checkpoint; run folder moved to $dead; fresh start" && launch $K
}

declare -a n=(0 0 0 0); gated=""; gpid=""; spid=""; noac=""
while :; do
  if [ -f $STOPPED ]; then stop_all "guard STOPPED"; log "guard STOPPED ($(cat $STOPPED)): exit, no launch and no evaluation"; exit 0; fi
  if [ "$(now)" -ge $backstop ]; then
    stop_all backstop; [ "$(now)" -ge $((backstop + 300)) ] && for g in $(pgids "$COPY"); do log "backstop: SIGKILL pgid $g"; kill -KILL -- -$g; done
  fi
  done=0; pending=0
  for K in $SEEDS; do
    final_ok $K && { done=$((done+1)); continue; }
    alive $K && continue
    [ ${n[$K]} -ge 4 ] && continue
    pending=$((pending+1))
    startable || continue
    on_ac || { [ -z "$noac" ] && log "on battery: no launch until AC power ($(batt))"; noac=1; continue; }
    lg=$(ls -t logs/${RUN}_s$K.*.log 2>/dev/null | head -1)
    if [ -n "$lg" ] && grep -q Traceback $lg; then log "s$K: Traceback in $lg; not restarted"; n[$K]=99; continue; fi
    if [ -d $R/${RUN}_s$K ]; then restart $K; else launch $K; fi
  done
  [ $done = 3 ] && break
  if any_alive; then
    if [ -z "$DRY" ]; then
      { [ -n "$gpid" ] && kill -0 $gpid 2>/dev/null; } || { [ -f $STOPPED ] || { bash "$here/guard_v31.sh" > /dev/null 2>&1 < /dev/null & gpid=$!; log "guard started pid $gpid"; }; }
      { [ -n "$spid" ] && kill -0 $spid 2>/dev/null; } || { bash "$here/rss_sampler.sh" > /dev/null 2>&1 < /dev/null & spid=$!; log "sampler started pid $spid"; }
      [ -z "$gated" ] && [ "$(now)" -ge $((first + 600)) ] && { gated=1; bash "$here/gate_a6.sh" > logs/gate_a6.$(date -u +%m%dT%H%M).txt 2>&1 & log "gate A6 written"; }
    fi
  else
    startable || { log "outside the window, nothing running: exit without evaluation"; exit 0; }
    [ $pending = 0 ] && { log "no copy left to launch ($done of 3 final): exit without evaluation"; exit 0; }
  fi
  sleep $SLEEP
done

bounded() {   # bounded NAME LOG ARGS...: one evaluation in its own process group; SIGTERM at the backstop
  local name=$1 lg=$2; shift 2
  startable || { log "$name: not started, the window is closing"; return 1; }
  on_ac || { log "$name: not started, on battery ($(batt))"; return 1; }
  [ -f $STOPPED ] && { log "$name: not started, guard stopped ($(cat $STOPPED))"; return 1; }
  nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i $EVAL "$@" > $lg 2>&1 < /dev/null &
  local p=$! g; g=$p
  while kill -0 $p 2>/dev/null; do
    [ "$(now)" -ge $backstop ] && { log "$name: SIGTERM at the backstop, pgid $g"; kill -TERM -- -$g; sleep 5; kill -KILL -- -$g 2>/dev/null; }
    sleep 5
  done
  wait $p; local rc=$?; log "$name: exit $rc"; return $rc
}
log "all three final.zip verified; V3_DEV evaluation ($(batt))"
bounded "V3_DEV evaluation" logs/${RUN}_30M_dev_eval.log --models $R/${RUN}_s{1,2,3}/final.zip --block V3_DEV --n 1000 \
  --out eval/${RUN}_30M_dev --workers 12 --chunks 12 || { log "EVALUATION INCOMPLETE: no curves; it resumes from its --out when rerun"; exit 0; }
# The joker reorder rule (AGENTS.md): the full ao_check on the 3,000 games before anything else reads them (council
# step 2, Astra F4; E1 could only check that AO1 fires).
if [ -z "$DRY" ]; then $PY scripts/ao_check.py eval/${RUN}_30M_dev >> $W 2>&1 && log "ao_check PASS" || log "AO_CHECK FAIL on eval/${RUN}_30M_dev: curves still run; do not read the result before this is resolved"; fi
pick() { ls $1/ckpt/ppo_*_steps.zip | sed -E 's/.*ppo_([0-9]+)_steps.zip/\1/' | sort -n | awk -v m=$2 '$1>=m{print; exit}'; }
for m in 5000000 10000000 15000000 20000000 25000000 final; do
  models=(); tag=$m
  for K in $SEEDS; do
    d=$R/${RUN}_s$K
    if [ $m = final ]; then rel=final.zip; else s=$(pick $d $m); rel=ckpt/ppo_${s}_steps.zip; tag=$s; fi
    verified $d $rel && models+=("$d/$rel")
  done
  [ ${#models[@]} = 3 ] || { log "CURVES INCOMPLETE: $m has ${#models[@]} of 3 verified models"; curves_bad=1; continue; }
  bounded "curve $tag" logs/curve_${RUN}_${tag}.log --models "${models[@]}" --block V3_DEV --n 200 \
    --out eval/curves/${RUN}_${tag}_dev200 --workers 12 --chunks 12 || { log "CURVES INCOMPLETE at $tag"; curves_bad=1; break; }
done
[ -z "${curves_bad:-}" ] && log "curves complete"
log "supervisor done"
exit 0
