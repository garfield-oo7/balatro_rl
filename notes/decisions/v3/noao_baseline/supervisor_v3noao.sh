#!/bin/bash
# No-AO baseline supervisor for one approved night (A2's supervisor_v3a2.sh with a smoke first, no stop time and an
# ao_check gate), run under launchd (install_night.sh), never from an agent's shell (13 Dec: copies started from an
# agent session were killed three times).
# Usage: supervisor_v3noao.sh YYYY-MM-DD [HHMM], the SGT date the night starts on and, only when the owner approved an
# earlier start, its SGT opening time (default 23:00). Keeps the Mac awake itself (caffeinate -w). Every time is
# absolute for that night (env.sh night_times): nothing starts before 23:00 or from 07:30 next morning, and from 07:50
# everything still running gets SIGTERM, then SIGKILL 5 minutes later. That backstop is how night 1 ends: the recipe
# has no stop time (owner, 14 Dec), and a killed copy resumes next night from its newest verified checkpoint.
# Every 60 s from 23:00:
# - first the smoke (smoke.sh), unless logs/smoke.PASS names this job copy's head and module (env.sh ident); a failed
#   smoke ends the night with nothing launched. Night 2 finds night 1's PASS and skips it;
# - launches only on AC power and never after a guard stop (logs/guard.STOPPED, checked again just before each launch);
# - a copy with no run folder starts fresh; a copy that is gone without a verified final.zip resumes from its newest
#   checkpoint whose zip and .resume.pkl both match their artifacts.jsonl lines (an older one if the newest save was
#   cut); a run folder with no verified checkpoint is renamed *_dead_<time> and the copy starts fresh. At most 4
#   launches per copy per night; never after a Traceback in the copy's newest log;
# - keeps its own guard and RSS sampler running while a copy runs; writes gate A6 10 minutes after the first launch.
# When all three copies have a final.zip that matches its ledger line and no copy runs: the V3_DEV evaluation (arm V3
# from the manifests, joker-order check on), ao_check on its output, then A2's curve points, each in its own process
# group under the same deadline. finalize_panel.py is not run here: it removes files, so it belongs to the close-out.
# Always exits 0.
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
smoke_current() { [ -f logs/smoke.PASS ] && [ "$(head -1 logs/smoke.PASS)" = "$(ident)" ]; }

night_times "$NIGHT" $OPEN_AT || { echo "usage: $0 YYYY-MM-DD [HHMM]" >> $W; exit 0; }
[ -z "$DRY" ] && caffeinate -i -w $$ &
log "supervisor start pid $$ night $NIGHT (opens $(date -u -r $opens +%FT%TZ)) $(batt)"
{ [ "$(now)" -lt $install_from ] || [ "$(now)" -ge $last_start ]; } && { log "not the night of $NIGHT: exit"; exit 0; }
until [ "$(now)" -ge $opens ]; do sleep $SLEEP; done
startable() { [ "$(now)" -ge $opens ] && [ "$(now)" -lt $last_start ]; }

bounded() {   # bounded NAME LOG CMD...: one job in its own process group; SIGTERM at the backstop
  local name=$1 lg=$2; shift 2
  startable || { log "$name: not started, the window is closing"; return 1; }
  on_ac || { log "$name: not started, on battery ($(batt))"; return 1; }
  [ -f $STOPPED ] && { log "$name: not started, guard stopped ($(cat $STOPPED))"; return 1; }
  nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i "$@" > $lg 2>&1 < /dev/null &
  local p=$! g; g=$p
  while kill -0 $p 2>/dev/null; do
    [ "$(now)" -ge $backstop ] && { log "$name: SIGTERM at the backstop, pgid $g"; kill -TERM -- -$g; sleep 5; kill -KILL -- -$g 2>/dev/null; }
    sleep 5
  done
  wait $p; local rc=$?; log "$name: exit $rc"; return $rc
}
launch() {   # launch K [--resume ZIP]: one copy in its own process group
  local K=$1; shift
  { [ -f $STOPPED ] || ! startable || ! on_ac; } && { log "s$K: launch refused (guard stop, window or battery)"; return 1; }
  n[$K]=$((n[$K]+1))
  local lg=logs/${RUN}_s$K.$(TZ=Asia/Singapore date -r "$(now)" +%m%d_%H%M%S).n${n[$K]}.log
  nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i $TRAIN $(recipe_args $K) "$@" > $lg 2>&1 < /dev/null &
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

declare -a n=(0 0 0 0); gated=""; gpid=""; spid=""; noac=""; smoked=""
while :; do
  if [ -f $STOPPED ]; then stop_all "guard STOPPED"; log "guard STOPPED ($(cat $STOPPED)): exit, no launch and no evaluation"; exit 0; fi
  if [ "$(now)" -ge $backstop ]; then
    stop_all backstop; [ "$(now)" -ge $((backstop + 300)) ] && for g in $(pgids "$COPY"); do log "backstop: SIGKILL pgid $g"; kill -KILL -- -$g; done
  fi
  if [ -z "$smoked" ]; then
    if smoke_current; then
      smoked=1; log "smoke: logs/smoke.PASS names this head and module ($(sed -n 2p logs/smoke.PASS)); not rerun"
    elif ! startable; then
      log "outside the window before a smoke passed: exit, nothing launched"; exit 0
    elif ! on_ac; then
      [ -z "$noac" ] && log "on battery: no smoke and no launch until AC power ($(batt))"; noac=1; sleep $SLEEP; continue
    else
      bounded smoke logs/smoke.out $SMOKE
      smoke_current || { log "SMOKE FAILED (logs/smoke.out, logs/v3noao_smoke*.log): no launch tonight"; exit 0; }
      smoked=1; log "smoke PASS ($(sed -n 2p logs/smoke.PASS))"
    fi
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
      { [ -n "$gpid" ] && kill -0 $gpid 2>/dev/null; } || { [ -f $STOPPED ] || { bash "$here/guard_v3noao.sh" > /dev/null 2>&1 < /dev/null & gpid=$!; log "guard started pid $gpid"; }; }
      { [ -n "$spid" ] && kill -0 $spid 2>/dev/null; } || { bash "$here/rss_sampler.sh" > /dev/null 2>&1 < /dev/null & spid=$!; log "sampler started pid $spid"; }
      [ -z "$gated" ] && [ "$(now)" -ge $((first + 600)) ] && { gated=1; bash "$here/gate_a6.sh" > logs/gate_a6.$(date -u +%m%dT%H%M).txt 2>&1 & log "gate A6 written"; }
    fi
  else
    startable || { log "outside the window, nothing running: exit without evaluation"; exit 0; }
    [ $pending = 0 ] && { log "no copy left to launch ($done of 3 final): exit without evaluation"; exit 0; }
  fi
  sleep $SLEEP
done

ev=eval/${RUN}_30M_dev
log "all three final.zip verified; V3_DEV evaluation ($(batt))"
bounded "V3_DEV evaluation" logs/${RUN}_30M_dev_eval.log $EVAL --models $R/${RUN}_s{1,2,3}/final.zip --block V3_DEV \
  --n 1000 --out $ev --workers 12 --chunks 12 || { log "EVALUATION INCOMPLETE: no curves; it resumes from its --out next night"; exit 0; }
$AOCHECK $ev > logs/${RUN}_30M_dev_ao_check.txt 2>&1 \
  || { log "AO CHECK FAILED (logs/${RUN}_30M_dev_ao_check.txt): the evaluation is not a result; no curves"; exit 0; }
log "ao_check PASS: no AO firing and no scripted swap in $ev"
pick() { ls $1/ckpt/ppo_*_steps.zip | sed -E 's/.*ppo_([0-9]+)_steps.zip/\1/' | sort -n | awk -v m=$2 '$1>=m{print; exit}'; }
for m in 5000000 10000000 15000000 20000000 25000000 final; do
  models=(); tag=$m
  for K in $SEEDS; do
    d=$R/${RUN}_s$K
    if [ $m = final ]; then rel=final.zip; else s=$(pick $d $m); rel=ckpt/ppo_${s}_steps.zip; tag=$s; fi
    verified $d $rel && models+=("$d/$rel")
  done
  [ ${#models[@]} = 3 ] || { log "CURVES INCOMPLETE: $m has ${#models[@]} of 3 verified models"; curves_bad=1; continue; }
  bounded "curve $tag" logs/curve_${RUN}_${tag}.log $EVAL --models "${models[@]}" --block V3_DEV --n 200 \
    --out eval/curves/${RUN}_${tag}_dev200 --workers 12 --chunks 12 || { log "CURVES INCOMPLETE at $tag"; curves_bad=1; break; }
done
[ -z "${curves_bad:-}" ] && log "curves complete"
log "supervisor done"
exit 0
