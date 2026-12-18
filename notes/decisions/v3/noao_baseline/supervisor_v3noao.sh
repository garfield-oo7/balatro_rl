#!/bin/bash
# No-AO baseline supervisor for one approved night (A2's supervisor_v3a2.sh with night modes, a smoke on night 1, no
# stop time and the ao_check and panel gates), run under launchd (install_night.sh), never from an agent's shell (13 Dec:
# copies started from an agent session were killed three times).
# Usage: supervisor_v3noao.sh MODE YYYY-MM-DD [HHMM]: the night's mode, the SGT date the night starts on and, only when
# the owner approved an earlier start, its SGT opening time (default 23:00). The mode runs exactly the jobs the owner
# approved for that night (night_plan.md "Night 1 job list", "Night 2 job list"):
# - night1: the smoke (unless logs/smoke.PASS names this job copy's head and module, env.sh ident), then the three
#   copies fresh. Refuses the night, with nothing run, if any copy's run folder exists when it starts: that is not
#   night 1. Within the night, a copy that is gone without a verified final.zip resumes from its newest verified
#   checkpoint, or, if it has none, its folder (made tonight) is renamed *_dead_<time> and it starts fresh again. No
#   evaluation: if all three finish, the evaluation waits for night 2's approval.
# - night2 (and any later night): resume only. No smoke: a logs/smoke.PASS that does not name this head and module
#   ends the night with nothing launched. A copy with no run folder, or with no checkpoint whose zip and .resume.pkl
#   both match artifacts.jsonl, is reported and not started; its folder stays as it is. When all three final.zip
#   verify and no copy runs: the V3_DEV evaluation, ao_check on it, the panel validity gate (scripts/panel_valid.py),
#   then A2's curve points, each followed by ao_check.
# Both modes: launches only on AC power and never after a guard stop (logs/guard.STOPPED, checked again just before
# each launch); at most 4 launches per copy per night; never after a Traceback in the copy's newest log; the guard
# (with its own copy of the deadline) and RSS sampler run while a copy runs; gate A6 is written 10 minutes after the
# first launch. Every time is absolute for that night (env.sh night_times): nothing starts before the opening time or
# from 07:30 next morning, and from 07:50 everything still running gets SIGTERM, then SIGKILL from 07:55. That backstop
# is how night 1 ends: the recipe has no stop time (owner, 14 Dec). Keeps the Mac awake itself (caffeinate -w).
# finalize_panel.py is not run here: it removes files, so it belongs to the close-out. Always exits 0.
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"
MODE=$1; NIGHT=$2; OPEN_AT=${3:-}; SLEEP=${SLEEP:-60}
cd "$J/run" || exit 0; mkdir -p logs
W=logs/supervisor.log; STOPPED=logs/guard.STOPPED
log() { echo "$(date -u -r "$(now)" +%FT%TZ) $*" >> $W; }
alive() { pgrep -f "run-name ${RUN}_s$1( |$)" >/dev/null; }
any_alive() { pgrep -f "$COPY" >/dev/null; }
me=$(ps -o pgid= -p $$ | tr -d ' ')
pgids() { for p in $(pgrep -f "$1"); do ps -o pgid= -p $p; done | tr -d ' ' | sort -u | grep -vx "$me"; }
batt() { pmset -g batt | grep -m1 drawing; }
final_ok() { verified $R/${RUN}_s$1 final.zip && ! alive $1; }
stop_all() { for g in $(pgids "$COPY"); do log "$1: SIGTERM pgid $g"; kill -TERM -- -$g; done; }
smoke_current() { [ -f logs/smoke.PASS ] && [ "$(head -1 logs/smoke.PASS)" = "$(ident)" ]; }

case $MODE in night1|night2) ;; *) echo "usage: $0 night1|night2 YYYY-MM-DD [HHMM]" >> $W; exit 0;; esac
night_times "$NIGHT" $OPEN_AT || { echo "usage: $0 night1|night2 YYYY-MM-DD [HHMM]" >> $W; exit 0; }
[ -z "$DRY" ] && caffeinate -i -w $$ &
log "supervisor start pid $$ $MODE night $NIGHT (opens $(date -u -r $opens +%FT%TZ)) $(batt)"
{ [ "$(now)" -lt $install_from ] || [ "$(now)" -ge $last_start ]; } && { log "not the night of $NIGHT: exit"; exit 0; }
if [ $MODE = night1 ]; then
  for K in $SEEDS; do
    [ -d $R/${RUN}_s$K ] && { log "night1: $R/${RUN}_s$K exists, so this is not night 1 (night2 resumes): exit, nothing run"; exit 0; }
  done
fi
until [ "$(now)" -ge $opens ]; do sleep $SLEEP; done
startable() { [ "$(now)" -ge $opens ] && [ "$(now)" -lt $last_start ]; }

bounded() {   # bounded NAME LOG CMD...: one job in its own process group; SIGTERM at the backstop, SIGKILL 5 min later
  local name=$1 lg=$2 termed=""; shift 2
  startable || { log "$name: not started, the window is closing"; return 1; }
  on_ac || { log "$name: not started, on battery ($(batt))"; return 1; }
  [ -f $STOPPED ] && { log "$name: not started, guard stopped ($(cat $STOPPED))"; return 1; }
  nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i "$@" > $lg 2>&1 < /dev/null &
  local p=$! g orphan="" t_orphan=0; g=$p
  # the leader (alive before setpgrp, when its group may not exist yet) or any process of its group: a job is over only
  # when its whole group is gone, so a worker that outlives a dead leader is stopped here, never left running
  while kill -0 $p 2>/dev/null || kill -0 -- -$g 2>/dev/null; do
    if [ "$(now)" -ge $backstop ]; then
      [ -z "$termed" ] && { termed=1; log "$name: SIGTERM at the backstop, pgid $g"; kill -TERM -- -$g; }
      [ "$(now)" -ge $((backstop + 300)) ] && { log "$name: SIGKILL 5 min after the backstop, pgid $g"; kill -KILL -- -$g 2>/dev/null; }
    elif ! kill -0 $p 2>/dev/null; then
      if [ -z "$orphan" ]; then
        orphan=1; t_orphan=$(now); log "$name: leader exited with survivors in pgid $g: SIGTERM"; kill -TERM -- -$g 2>/dev/null
      elif [ "$(now)" -ge $((t_orphan + 60)) ]; then
        log "$name: survivors 60 s after the SIGTERM: SIGKILL pgid $g"; kill -KILL -- -$g 2>/dev/null
      fi
    fi
    sleep 5
  done
  wait $p; local rc=$?
  [ -n "$orphan" ] && [ $rc -eq 0 ] && rc=1   # survivors mean the job did not end cleanly: never a pass
  log "$name: exit $rc"; return $rc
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
restart() {   # a copy with a run folder that is gone without a verified final: its newest verified bundle
  local K=$1 d=$R/${RUN}_s$1 out z
  out=$(newest_bundle $d)
  for z in $(echo "$out" | sed -n 's/^cut //p'); do log "s$K: checkpoint $z not verified against artifacts.jsonl (save cut?); trying an older one"; done
  z=$(echo "$out" | sed -n 's/^ok //p')
  if [ -n "$z" ]; then
    launch $K --resume $d/ckpt/ppo_${z}_steps.zip && log "s$K: resumed from step $z (zip sha256 $(sha $d/ckpt/ppo_${z}_steps.zip))"
    return
  fi
  if [ $MODE = night2 ]; then   # night 2 never starts a copy fresh: the copy stops, its folder stays for the report
    log "s$K: no verified checkpoint in $d; not restarted (night 2 never starts a copy fresh): REPORT"; n[$K]=99; return
  fi
  local dead=${d}_dead_$(TZ=Asia/Singapore date -r "$(now)" +%m%d_%H%M%S)   # night 1: the folder was made tonight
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
    elif [ $MODE = night2 ]; then
      log "night2: logs/smoke.PASS does not name this head and module ($(ident)); night 2 runs no smoke: exit, nothing launched"; exit 0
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
    if [ -d $R/${RUN}_s$K ]; then restart $K
    elif [ $MODE = night2 ]; then log "s$K: no run folder; not started (night 2 never starts a copy fresh): REPORT"; n[$K]=99
    else launch $K; fi
  done
  if [ $done = 3 ]; then
    [ $MODE = night1 ] && { log "night1: all three final.zip verified; the evaluation waits for night 2's approval: exit"; exit 0; }
    break
  fi
  if any_alive; then
    if [ -z "$DRY" ]; then
      { [ -n "$gpid" ] && kill -0 $gpid 2>/dev/null; } || { [ -f $STOPPED ] || { bash "$here/guard_v3noao.sh" $NIGHT > /dev/null 2>&1 < /dev/null & gpid=$!; log "guard started pid $gpid"; }; }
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
  --n 1000 --out $ev --workers 12 --chunks 12 \
  || { log "EVALUATION INCOMPLETE: no curves. A later night resumes it from $ev, unless a kill cut a line of $ev/ckpt (night_plan.md 'A torn evaluation line')"; exit 0; }
$AOCHECK $ev > logs/${RUN}_30M_dev_ao_check.txt 2>&1 \
  || { log "AO CHECK FAILED (logs/${RUN}_30M_dev_ao_check.txt): the evaluation is not a result; no curves"; exit 0; }
log "ao_check PASS: no AO firing and no scripted swap in $ev"
$PANEL $ev > logs/${RUN}_30M_dev_panel_valid.txt 2>&1 \
  || { log "PANEL INVALID (logs/${RUN}_30M_dev_panel_valid.txt): the evaluation is not a result; no curves"; exit 0; }
log "panel valid: three expected models, 1,000 V3_DEV deals each, no masked action, dead end or truncation"
pick() { ls $1/ckpt/ppo_*_steps.zip | sed -E 's/.*ppo_([0-9]+)_steps.zip/\1/' | sort -n | awk -v m=$2 '$1>=m{print; exit}'; }
for m in 5000000 10000000 15000000 20000000 25000000 final; do
  models=(); tag=$m
  for K in $SEEDS; do
    d=$R/${RUN}_s$K
    if [ $m = final ]; then rel=final.zip; else s=$(pick $d $m); rel=ckpt/ppo_${s}_steps.zip; tag=$s; fi
    verified $d $rel && models+=("$d/$rel")
  done
  [ ${#models[@]} = 3 ] || { log "CURVES INCOMPLETE: $m has ${#models[@]} of 3 verified models"; curves_bad=1; continue; }
  cv=eval/curves/${RUN}_${tag}_dev200
  bounded "curve $tag" logs/curve_${RUN}_${tag}.log $EVAL --models "${models[@]}" --block V3_DEV --n 200 \
    --out $cv --workers 12 --chunks 12 || { log "CURVES INCOMPLETE at $tag"; curves_bad=1; break; }
  $AOCHECK $cv > logs/curve_${RUN}_${tag}_ao_check.txt 2>&1 \
    || { log "CURVE AO CHECK FAILED at $tag (logs/curve_${RUN}_${tag}_ao_check.txt): that curve point is not a result"; curves_bad=1; continue; }
done
[ -z "${curves_bad:-}" ] && log "curves complete"
log "supervisor done"
exit 0
