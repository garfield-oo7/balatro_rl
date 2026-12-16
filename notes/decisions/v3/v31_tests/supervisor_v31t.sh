#!/bin/bash
# v3.1 tests L and S supervisor (../v31/supervisor_v31.sh with two arms in sequence), run under launchd inside
# caffeinate -i (install_run.sh), never from an agent's shell. Usage: supervisor_v31t.sh YYYY-MM-DD [HHMM].
# For arm L, then arm S, every 60 s:
# - launches only on AC power and never after a guard stop (logs/guard.STOPPED, checked again just before each launch);
# - a copy with no run folder starts fresh; a copy that is gone without a verified final.zip resumes from its newest
#   checkpoint whose zip and .resume.pkl both match their artifacts.jsonl lines; a run folder with no verified
#   checkpoint is renamed *_dead_<time> and the copy starts fresh. At most 4 launches per copy; never after a
#   Traceback in the copy's newest log;
# - keeps its own guard and RSS sampler running while a copy runs; writes the speed gate 10 minutes after the arm's
#   first launch.
# When the arm's three copies have a final.zip that matches its ledger line and no copy runs: the curve evaluation
# (first 200 V3_DEV deals x 3 copies, as v3.1's dev200 curve points), ao_check on it, then gate_5m.py ->
# logs/gate_5m_<run>.txt, then "arm X done". A failed evaluation is logged INCOMPLETE and arm S still starts (the
# evaluation resumes from its --out when rerun); a guard stop, or an arm that ends without three finals, ends the
# supervisor without starting the next arm. Always exits 0.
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
log "supervisor start pid $$ night $NIGHT (opens $(date -u -r $opens +%FT%TZ)) arms $ARMS $(batt)"
{ [ "$(now)" -lt $install_from ] || [ "$(now)" -ge $last_start ]; } && { log "outside the run's bounds for $NIGHT: exit"; exit 0; }
until [ "$(now)" -ge $opens ]; do sleep $SLEEP; done
startable() { [ "$(now)" -ge $opens ] && [ "$(now)" -lt $last_start ]; }

launch() {   # launch K [--resume ZIP]: one copy of the current arm in its own process group
  local K=$1; shift
  { [ -f $STOPPED ] || ! startable || ! on_ac; } && { log "${RUN}_s$K: launch refused (guard stop, window or battery)"; return 1; }
  n[$K]=$((n[$K]+1))
  local lg=logs/${RUN}_s$K.$(TZ=Asia/Singapore date -r "$(now)" +%m%d_%H%M%S).n${n[$K]}.log
  nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i env TZ=Asia/Singapore $TRAIN $(recipe_args $K $ARM) "$@" \
    > $lg 2>&1 < /dev/null &
  first=${first:-$(now)}
  log "${RUN}_s$K: launch ${n[$K]} ${*:-fresh} pid $! log $lg ($(batt))"
}
restart() {   # a copy that is gone without a verified final: newest verified bundle, else a fresh start
  local K=$1 d=$R/${RUN}_s$1 z
  for z in $(ls $d/ckpt/ppo_*_steps.zip 2>/dev/null | sed 's/.*ppo_\([0-9]*\)_steps.zip/\1/' | sort -rn); do
    if verified $d ckpt/ppo_${z}_steps.zip && verified $d ckpt/ppo_${z}_steps.resume.pkl; then
      launch $K --resume $d/ckpt/ppo_${z}_steps.zip && log "${RUN}_s$K: resumed from step $z (zip sha256 $(sha $d/ckpt/ppo_${z}_steps.zip))"
      return
    fi
    log "${RUN}_s$K: checkpoint $z not verified against artifacts.jsonl (save cut?); trying an older one"
  done
  local dead=${d}_dead_$(TZ=Asia/Singapore date -r "$(now)" +%m%d_%H%M%S)
  mv $d $dead && log "${RUN}_s$K: no verified checkpoint; run folder moved to $dead; fresh start" && launch $K
}

train_arm() {   # returns 0 when the arm's three finals are verified, 1 when the supervisor should exit
  local done pending lg
  while :; do
    if [ -f $STOPPED ]; then stop_all "guard STOPPED"; log "guard STOPPED ($(cat $STOPPED)): exit, no launch and no evaluation"; return 1; fi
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
      if [ -n "$lg" ] && grep -q Traceback $lg; then log "${RUN}_s$K: Traceback in $lg; not restarted"; n[$K]=99; continue; fi
      if [ -d $R/${RUN}_s$K ]; then restart $K; else launch $K; fi
    done
    [ $done = 3 ] && return 0
    if any_alive; then
      if [ -z "$DRY" ]; then
        { [ -n "$gpid" ] && kill -0 $gpid 2>/dev/null; } || { [ -f $STOPPED ] || { bash "$here/guard_v31t.sh" > /dev/null 2>&1 < /dev/null & gpid=$!; log "guard started pid $gpid"; }; }
        { [ -n "$spid" ] && kill -0 $spid 2>/dev/null; } || { bash "$here/rss_sampler.sh" > /dev/null 2>&1 < /dev/null & spid=$!; log "sampler started pid $spid"; }
        [ -z "$gated" ] && [ "$(now)" -ge $((first + 600)) ] && { gated=1; bash "$here/gate_a6.sh" > logs/gate_a6.${RUN}.$(date -u +%m%dT%H%M).txt 2>&1 & log "gate A6 written (${RUN})"; }
      fi
    else
      startable || { log "outside the window, nothing running: exit without evaluation"; return 1; }
      [ $pending = 0 ] && { log "${RUN}: no copy left to launch ($done of 3 final): exit without evaluation"; return 1; }
    fi
    sleep $SLEEP
  done
}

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

gpid=""; spid=""; noac=""
for ARM in $ARMS; do
  RUN=$(arm_run $ARM); echo $ARM > logs/arm
  declare -a n=(0 0 0 0); first=""; gated=""
  log "arm $ARM ($RUN): start"
  train_arm || { log "supervisor done (arm $ARM did not finish)"; exit 0; }
  log "arm $ARM: all three final.zip verified; curve evaluation ($(batt))"
  out=eval/${RUN}_5M_dev200
  if bounded "arm $ARM curve evaluation" logs/curve_${RUN}_5M.log --models $R/${RUN}_s{1,2,3}/final.zip --block V3_DEV \
       --n 200 --out $out --workers 12 --chunks 12; then
    $AOCHECK $out >> $W 2>&1 && log "arm $ARM ao_check PASS" || log "AO_CHECK FAIL on $out: do not read arm $ARM before this is resolved"
    $GATE $RUN > logs/gate_5m_${RUN}.txt 2>&1; log "arm $ARM gate written: $(tail -1 logs/gate_5m_${RUN}.txt)"
  else
    log "arm $ARM EVALUATION INCOMPLETE: no gate; it resumes from its --out when rerun"
  fi
  [ -f $STOPPED ] && { log "guard STOPPED ($(cat $STOPPED)): exit, no further arm"; exit 0; }
  log "arm $ARM done"
done
log "supervisor done"
exit 0
