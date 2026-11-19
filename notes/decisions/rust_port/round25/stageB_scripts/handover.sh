#!/bin/bash
# One-shot (Mac; A2 r5 item 8): run after `touch logs/STOP_queue_mac`. Waits for the retired runner.sh to exit at its
# chunk boundary, then starts dispatcher.sh under caffeinate -i on queue_mac_A2.tsv (a file runner.sh never reads).
J=$HOME/personal_projects/balatro_rl/jobs/shop25; L=$J/logs; PY=$HOME/personal_projects/balatro_rl/.venvs/py-rust023/bin/python
mkdir $L/handover.lock 2>/dev/null || { echo "handover already armed"; exit 1; }
while pgrep -f "logs/runner\.sh" >/dev/null; do sleep 5; done
echo "$(date -u +%FT%TZ) handover: runner.sh gone; starting dispatcher.sh on queue_mac_A2.tsv" >> $L/runner_mac.log
cd $J
nohup caffeinate -i bash $L/dispatcher.sh $PY 12 $L/queue_mac_A2.tsv >> $L/runner_mac.log 2>&1 &
sleep 20; echo "$(date -u +%FT%TZ) handover: $(pgrep -fl 'logs/(runner|dispatcher)\.sh' | grep -v caffeinate | head -3 | tr '\n' ';')" >> $L/runner_mac.log
rmdir $L/handover.lock
