#!/bin/bash
# shop25 Mac power guard (A2; runs on the Mac). Every 10 s: touches logs/guard.alive, reads `pmset -g batt`.
# Allowed = AC Power, or a valid logs/PERMIT_BATTERY (line 1 expiry epoch; line 2 the owner's words). The permission
# lasts until the expiry or until the Mac is next seen on AC, whichever is first: on AC the guard retires the file
# into power_events.log, so a later unplug needs a new yes. Not allowed: sends SIGSTOP to the running
# chunk's process group (logs/chunk.pgid, set by runner2) on every pass while paused, so late children are caught,
# checks every member shows state T, and records PAUSE CONFIRMED once; guard.state = paused (runner2's gate stays shut).
# Allowed again: SIGCONT to the group, guard.state = running. Every transition is one line in logs/power_events.log
# with a sequential id (append-only); the Linux watcher wakes on ids above its acknowledged one.
J=${SHOP25_J:-~/personal_projects/balatro_rl/jobs/shop25}; L=$J/logs
power() { ${SHOP25_POWER_CMD:-pmset -g batt} 2>/dev/null | head -1; }
permit() { [ -e $L/PERMIT_BATTERY ] && [ "$(date +%s)" -lt "$(head -1 $L/PERMIT_BATTERY)" ] 2>/dev/null; }
ev() { local n=$(( $(cat $L/power_events.log 2>/dev/null | wc -l) + 1 )); echo "$n $(date -u +%FT%TZ) $*" >> $L/power_events.log; }
if ! mkdir $L/guard.lock 2>/dev/null; then
  o=$(cat $L/guard.lock/pid 2>/dev/null); [ -n "$o" ] && kill -0 "$o" 2>/dev/null && { echo "guard $o already running"; exit 1; }
fi
echo $$ > $L/guard.lock/pid; trap 'rm -rf $L/guard.lock' EXIT
susp=0; conf=0
echo running > $L/guard.state; ev "GUARD START $(power)"
while true; do
  touch $L/guard.alive
  p=$(power); ok=0
  case "$p" in *"AC Power"*) ok=1;; esac
  [ $ok = 0 ] && permit && ok=1
  if [ $ok = 1 ] && [ -e $L/PERMIT_BATTERY ] && case "$p" in *"AC Power"*) true;; *) false;; esac; then
    ev "PERMIT RETIRED (AC seen): $(tr '\n' ' ' < $L/PERMIT_BATTERY)"; rm -f $L/PERMIT_BATTERY; fi
  g=$(cat $L/chunk.pgid 2>/dev/null)
  [ -n "$g" ] && ! ps -o command= -p $g 2>/dev/null | grep -q panel && g=""   # stale or reused pgid: not a panel
  if [ $ok = 0 ]; then
    [ $susp = 0 ] && { echo paused > $L/guard.state; susp=1; conf=0; ev "BATTERY ${p:-no power reading}"; }
    left=""
    if [ -n "$g" ] && kill -0 -- -$g 2>/dev/null; then
      kill -STOP -- -$g 2>/dev/null
      for m in $(pgrep -g $g); do ps -o stat= -p $m | grep -q T || left="$left $m"; done
      n=$(pgrep -g $g | wc -l | tr -d ' ')
    else n=0; fi
    if [ -z "$left" ] && [ $conf = 0 ]; then conf=1; ev "PAUSE CONFIRMED: $n processes stopped (pgid ${g:-none})"; fi
  elif [ $susp = 1 ]; then
    [ -n "$g" ] && kill -CONT -- -$g 2>/dev/null
    susp=0; echo running > $L/guard.state; ev "RESUMED: $p$( [ -e $L/PERMIT_BATTERY ] && permit && echo "; PERMIT_BATTERY $(sed -n 2p $L/PERMIT_BATTERY)")"
  fi
  sleep 10
done
