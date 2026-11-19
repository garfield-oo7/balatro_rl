#!/bin/bash
# shop25 dispatcher watchdog (A2 r5). Usage: watchdog.sh DISPATCHER_PID JOBDIR. Every 5 s: if the dispatcher is gone
# (pid dead, or no longer a dispatcher.sh), kill the running chunk's process group (it would otherwise run unsupervised
# through an unplug), record it in power_events.log and exit. The chunk then reruns whole under A2 item 7.
D=$1; L=$2/logs
while true; do
  if ! kill -0 $D 2>/dev/null || ! ps -o command= -p $D 2>/dev/null | grep -q "dispatcher\.sh"; then
    g=$(cat $L/chunk.pgid 2>/dev/null); m=$( [ -n "$g" ] && pgrep -g $g 2>/dev/null | tr '\n' ' ')
    [ -n "$m" ] && kill -KILL -- -$g 2>/dev/null
    n=$(( $(cat $L/power_events.log 2>/dev/null | wc -l) + 1 ))
    echo "$n $(date -u +%FT%TZ) DISPATCHER LOST (pid $D): killed chunk group ${g:-none} (${m:-no processes})" >> $L/power_events.log
    exit 0
  fi
  sleep 5
done
