#!/bin/bash
# Stage 1 step 8 speed table, Linux box: rows interleaved round by round, core 4, one thread. Output: linux.jsonl, load_*.txt
set -u
W=/home/lostcase/.t3/worktrees/balatro_rl
PY42=~/.cache/jdvenvs/py-42404f6/bin/python; PY23=~/.cache/jdvenvs/py-rust023/bin/python
OLD=$W/pre-rust-port; NEW=$W/jackdaw-rust-upgrade
D=$(cd "$(dirname "$0")" && pwd); cd "$D"
B="taskset -c 4 env OMP_NUM_THREADS=1"
snap() { { date -Is; uptime; echo "governor cpu4: $(cat /sys/devices/system/cpu/cpu4/cpufreq/scaling_governor) cur $(cat /sys/devices/system/cpu/cpu4/cpufreq/scaling_cur_freq) kHz";
  ps -eo pid,psr,pcpu,etime,args --sort=-pcpu | head -12 | cut -c1-150; } > "load_$1.txt"; }
snap before
(cd $NEW && $B $PY23 scripts/machine.py) > machine.txt 2>&1
: > linux.jsonl
for rep in 1 2 3 4 5; do
  for cfg in "500 218" "640 218" "500 200"; do
    $B $PY42 -I bench_speed.py $OLD plain $cfg 20000 $rep >> linux.jsonl
    $B $PY23 -I bench_speed.py $NEW plain $cfg 20000 $rep >> linux.jsonl
  done
  $B $PY23 -I bench_speed.py $NEW fast 0 0 20000 $rep >> linux.jsonl
  $B $PY23 -I bench_speed.py $NEW fast 0 0 200000 $rep >> linux.jsonl
  snap "rep$rep"
done
snap after
for k in "$OLD plain 500 218 $PY42 py42404f6" "$NEW plain 500 218 $PY23 compat" "$NEW fast 0 0 $PY23 fast"; do
  set -- $k; $B $5 -I bench_speed.py $1 $2 $3 $4 20000 0 profile > "profile_$6.txt" 2>&1
done
echo done
