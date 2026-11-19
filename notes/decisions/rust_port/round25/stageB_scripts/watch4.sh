#!/bin/bash
# shop25 Stage B watcher (Linux; A2 + A3 item 6: logs/mac_unreach persists an outage across restarts; logs/failed_ack
# lists FAILED markers of recorded excluded attempts, which no longer wake).
# Base rules (A2): Every 60 s one bounded probe of the Mac (timeout 60 s) and the Linux checks; exits,
# waking the thread, with every reason found in that pass: FAILED markers (either machine); new Mac power events (ids
# above logs/power_ack; the thread writes the last handled id there); no Mac dispatcher (runner.sh or dispatcher.sh, or
# a handover in progress) = RUNNER_GONE with dispatcher.state; state idle unless logs/idle_ack; dispatcher.alive older
# than 60 s; three failed probes in a row; the Linux runner ending (until
# logs/linux_ended_ack); with logs/mac_away (Mac known to be away) failed probes do not wake, the Mac answering
# again after 3+ failures does; A1's 13:50 SGT cutoff window while A2 is not adopted (until logs/A2_adopted).
J=~/personal_projects/balatro_rl/jobs/shop25; fails=0
CUT=$(date -u -d 2026-11-19T05:50:00Z +%s)
while true; do
  why=""
  ack=$(cat $J/logs/power_ack 2>/dev/null || echo 0)
  m=$(timeout 60 ssh -o ConnectTimeout=15 -o ServerAliveInterval=10 -o ServerAliveCountMax=2 mac "bash -s -- $ack" 2>/dev/null <<'PROBE'
L=~/personal_projects/balatro_rl/jobs/shop25/logs
for f in $L/../out/B*/FAILED; do [ -e "$f" ] && echo "FAILED $f"; done  # Mac excluded attempts: filtered on Linux
[ -e $L/power_events.log ] && awk -v a="$1" '$1+0 > a+0 {print "EVENT " $0}' $L/power_events.log
if pgrep -f "logs/runner\.sh" >/dev/null; then :; elif pgrep -f "logs/dispatcher\.sh" >/dev/null; then
  [ "$(cat $L/dispatcher.state 2>/dev/null)" = idle ] && echo "STATE idle"
  [ -e $L/dispatcher.alive ] && [ $(( $(date +%s) - $(stat -f %m $L/dispatcher.alive) )) -gt 60 ] && echo "DISPATCHER_STALE"
elif [ -e $L/handover.lock ]; then :
else echo "RUNNER_GONE dispatcher.state=$(cat $L/dispatcher.state 2>/dev/null)"; fi
echo "TAIL $(tail -1 $L/runner_mac.log)"; echo ALIVE
PROBE
)
  if [ "${m##*$'\n'}" != "ALIVE" ]; then
    fails=$((fails+1))
    if [ $fails -ge 3 ] && [ ! -e $J/logs/mac_unreach ]; then
      date -u +%FT%TZ > $J/logs/mac_unreach
      [ ! -e $J/logs/mac_away ] && why="$why
MAC UNREACHABLE (3 failed probes; logs/mac_unreach written)"
    fi
  else
    [ -e $J/logs/mac_unreach ] && { mv $J/logs/mac_unreach $J/logs/mac_unreach_cleared_$(date +%s); why="$why
MAC BACK (answering again after being unreachable)"; }
    fails=0
    r=$(echo "$m" | grep -E '^(FAILED|EVENT|RUNNER_GONE|DISPATCHER_STALE)' | grep -v -F -f <(sed 's/^/FAILED /' $J/logs/failed_ack 2>/dev/null; echo "@@none@@"))
    [ ! -e $J/logs/idle_ack ] && r="$r
$(echo "$m" | grep '^STATE idle')"
    r=$(echo "$r" | sed '/^$/d'); [ -n "$r" ] && why="$why
MAC: $r
$(echo "$m" | grep '^TAIL')"
  fi
  for f in $J/out/B*/FAILED; do [ -e "$f" ] && ! grep -qxF "$f" $J/logs/failed_ack 2>/dev/null && why="$why
LINUX FAILED $f"; done
  if [ ! -e $J/logs/linux_ended_ack ] && ! systemctl --user is-active -q shop25-stageB-linux; then
    why="$why
LINUX runner ended: $(tail -1 $J/logs/runner_linux.log)"; fi
  if [ $(date -u +%s) -ge $CUT ] && [ ! -e $J/logs/A2_adopted ] && [ ! -e $J/logs/cutoff_done ]; then
    why="$why
CUTOFF window (A2 not adopted)"; fi
  [ -n "$why" ] && { echo "$why"; break; }
  sleep 60
done
date -u +%H:%M
