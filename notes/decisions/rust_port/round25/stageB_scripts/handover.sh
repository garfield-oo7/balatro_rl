#!/bin/bash
# One-shot (Mac; A2 item 8): after `touch logs/STOP_queue_mac`, waits for the retired runner.sh to exit at its chunk
# boundary, then starts the power guard, waits until it is ready (guard.alive fresh, guard.state running), then starts
# runner2.sh under caffeinate -i on the same queue. runner2's lock and its runner.sh check keep one dispatcher.
J=~/personal_projects/balatro_rl/jobs/shop25; L=$J/logs; PY=~/personal_projects/balatro_rl/.venvs/py-rust023/bin/python
mkdir $L/handover.lock 2>/dev/null || { echo "handover already armed"; exit 1; }
while pgrep -f "logs/runner\.sh" >/dev/null; do sleep 5; done
echo "$(date -u +%FT%TZ) handover: runner.sh gone; starting guard" >> $L/runner_mac.log
cd $J
nohup bash $L/power_guard.sh >> $L/guard.out 2>&1 &
for i in $(seq 1 12); do sleep 5; [ "$(cat $L/guard.state 2>/dev/null)" = running ] && [ -e $L/guard.alive ] && break; done
echo "$(date -u +%FT%TZ) handover: guard state $(cat $L/guard.state 2>/dev/null); starting runner2" >> $L/runner_mac.log
nohup caffeinate -i bash $L/runner2.sh $PY 12 $L/queue_mac.tsv >> $L/runner_mac.log 2>&1 &
rmdir $L/handover.lock
