#!/bin/bash
# The v3.1 thread's event watcher (launched by the thread as a background command, re-armed at each wake-up): checks
# every 60 s and exits at the first event so the thread wakes at once (A2's guard stop went 75 minutes unreported).
# Events: logs/guard.STOPPED; a Traceback in any copy's log; the supervisor logging an end state or a failure; the
# supervisor no longer running. With no event it exits after MAX seconds (default 6600 s) as the heartbeat.
J=${J:-$HOME/personal_projects/balatro_rl/jobs/v31}; MAX=${1:-6600}; t0=$(date +%s); cd "$J/run" || exit 1
seen=$(cat logs/supervisor.log 2>/dev/null | wc -l)
while :; do
  [ -f logs/guard.STOPPED ] && { echo "EVENT guard STOPPED: $(cat logs/guard.STOPPED)"; tail -3 logs/guard.log; exit 0; }
  tb=$(grep -l Traceback logs/v3_1_s*.log 2>/dev/null) && { echo "EVENT Traceback in: $tb"; exit 0; }
  new=$(tail -n +$((seen + 1)) logs/supervisor.log 2>/dev/null | grep -E "INCOMPLETE|AO_CHECK FAIL|exit without|no copy left|Traceback|curves complete|supervisor done|resumed|launch refused|no verified")
  [ -n "$new" ] && { echo "EVENT supervisor: $new"; exit 0; }
  pgrep -f "supervisor_v31[.]sh 20" >/dev/null || { echo "EVENT supervisor not running"; tail -3 logs/supervisor.log; exit 0; }
  [ $(( $(date +%s) - t0 )) -ge $MAX ] && { echo "HEARTBEAT $(TZ=Asia/Singapore date '+%F %H:%M SGT')"; tail -1 logs/heartbeats.tsv 2>/dev/null; exit 0; }
  sleep 60
done
