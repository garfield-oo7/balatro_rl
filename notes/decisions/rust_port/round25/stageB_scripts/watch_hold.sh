#!/bin/bash
# shop25 Linux-only watcher while the owner holds the Mac (no Mac scripts until 22:00 SGT, 19 Nov). Every 60 s: Linux
# FAILED markers not in logs/failed_ack. Every 5 min: a bare connection test (`ssh mac true`, runs nothing on the Mac);
# wakes MAC REACHABLE once it answers (no test while logs/mac_frozen exists: dispatcher frozen by the thread). Wakes HOLD ENDED at 14:00Z (22:00 SGT).
J=~/personal_projects/balatro_rl/jobs/shop25; END=$(date -u -d 2026-11-19T14:00:00Z +%s); i=0
while true; do
  why=""
  for f in $J/out/B*/FAILED; do [ -e "$f" ] && ! grep -qxF "$f" $J/logs/failed_ack 2>/dev/null && why="$why
LINUX FAILED $f"; done
  if [ ! -e $J/logs/mac_frozen ] && [ $((i % 5)) = 0 ] && timeout 30 ssh -o ConnectTimeout=15 -o BatchMode=yes mac true 2>/dev/null; then why="$why
MAC REACHABLE (bare connection test)"; fi
  [ $(date -u +%s) -ge $END ] && why="$why
HOLD ENDED (22:00 SGT)"
  [ -n "$why" ] && { echo "$why"; date -u +%H:%M; break; }
  i=$((i+1)); sleep 60
done
