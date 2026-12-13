#!/bin/bash
# When all three Ablation A copies have final.zip (30M), evaluate them on V3_DEV like v3.0 (1,000 deals each, greedy, V3AO1).
cd ~/personal_projects/balatro_rl/jobs/v3a/run
R=runs/jackdaw_0.2.3
echo "WAITING $(date -u +%FT%TZ)" > logs/eval_queue.status
sleep 120
while pgrep -f "run-name v3_0_myopic_[s]" >/dev/null || pgrep -f "bash watchdog_v3a.sh" >/dev/null; do sleep 60; done
for K in 1 2 3; do [ -f $R/v3_0_myopic_s$K/final.zip ] || { echo "NO EVAL: s$K has no final.zip $(date -u +%FT%TZ)" > logs/eval_queue.status; exit 1; }; done
echo "EVAL START $(date -u +%FT%TZ) $(pmset -g batt | head -1)" > logs/eval_queue.status
caffeinate -i nice .venvs/py-v3/bin/python scripts/v3_eval.py --models $R/v3_0_myopic_s{1,2,3}/final.zip --block V3_DEV --n 1000 \
  --out eval/v3_0_myopic_30M_dev --workers 12 --chunks 12 > logs/v3_0_myopic_30M_dev_eval.log 2>&1
echo "EVAL EXIT $? $(date -u +%FT%TZ)" >> logs/eval_queue.status
