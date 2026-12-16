#!/bin/bash
# The v3.1 tests thread's event watcher (../v31/watch.sh for jobs/v31t; run by the thread as a background command,
# re-armed at each wake-up): checks every 60 s and exits at the first event so the thread wakes at once.
# Events: logs/guard.STOPPED; a Traceback in any copy's log; the supervisor logging an end state, a failure, "arm L
# done", "arm S done" or "gate written"; the supervisor no longer running. With no event it exits after MAX seconds
# (default 6600 s) as the heartbeat.
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"
MAX=${1:-6600}; t0=$(date +%s); cd "$J/run" || exit 1
seen=$(cat logs/supervisor.log 2>/dev/null | wc -l)
while :; do
  [ -f logs/guard.STOPPED ] && { echo "EVENT guard STOPPED: $(cat logs/guard.STOPPED)"; tail -3 logs/guard.log; exit 0; }
  tb=$(grep -l Traceback logs/${BASE}[LS]_s*.log 2>/dev/null) && { echo "EVENT Traceback in: $tb"; exit 0; }
  new=$(tail -n +$((seen + 1)) logs/supervisor.log 2>/dev/null | grep -E "INCOMPLETE|AO_CHECK FAIL|exit without|no copy left|Traceback|gate written|arm [LS] done|supervisor done|resumed|launch refused|no verified")
  [ -n "$new" ] && { echo "EVENT supervisor: $new"; exit 0; }
  pgrep -f "supervisor_v31t[.]sh 20" >/dev/null || { echo "EVENT supervisor not running"; tail -3 logs/supervisor.log; exit 0; }
  [ $(( $(date +%s) - t0 )) -ge $MAX ] && { echo "HEARTBEAT $(TZ=Asia/Singapore date '+%F %H:%M SGT')"; tail -1 logs/heartbeats.tsv 2>/dev/null; exit 0; }
  sleep 60
done
