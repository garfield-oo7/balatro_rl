#!/bin/bash
# Stage 2 step 13 speed table, Linux box: rows interleaved round by round, core 5, one thread, one process at a time.
# Output (here): linux.jsonl, load_*.txt, machine.txt; per-call cost runs: cost_<engine>_<kind>.json in /tmp/jru/stage2_1113/speed13
set -u
W=/home/lostcase/.t3/worktrees/balatro_rl
PY42=~/.cache/jdvenvs/py-42404f6/bin/python; PY23=~/.cache/jdvenvs/py-rust023/bin/python
OLD=$W/pre-rust-port; NEW=$W/jackdaw-rust-upgrade
D=$(cd "$(dirname "$0")" && pwd); cd "$D"
C=/tmp/jru/stage2_1113/speed13; mkdir -p $C
B="taskset -c 5 env OMP_NUM_THREADS=1"
snap() { { date -Is; uptime; echo "governor cpu5: $(cat /sys/devices/system/cpu/cpu5/cpufreq/scaling_governor) cur $(cat /sys/devices/system/cpu/cpu5/cpufreq/scaling_cur_freq) kHz";
  ps -eo pid,psr,pcpu,etime,args --sort=-pcpu | head -12 | cut -c1-150; } > "load_$1.txt"; }
snap before
(cd $NEW && $B $PY23 scripts/machine.py) > machine.txt 2>&1
: > linux.jsonl
for rep in 1 2 3; do
  for k in run07 run10 legacy; do
    $B $PY42 -I bench_speed2.py $OLD $k 20000 $rep >> linux.jsonl
    $B $PY23 -I bench_speed2.py $NEW $k 20000 $rep >> linux.jsonl
  done
  snap "rep$rep"
done
for k in run07 run10 legacy; do
  $B $PY42 -I bench_speed2.py $OLD $k 5000 0 cost $C/cost_py_$k.json >> linux_cost.jsonl
  $B $PY23 -I bench_speed2.py $NEW $k 5000 0 cost $C/cost_rs_$k.json >> linux_cost.jsonl
done
snap after
echo done
