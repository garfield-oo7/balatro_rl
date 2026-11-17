#!/bin/bash
# Mac column (one process at a time; macOS has no taskset). Run on the Mac from ~/jru/port/notes/decisions/rust_port/stage2/build/speed13.
# Output: ~/jru/stage2_1113/speed13/{mac.jsonl,mac_cost.jsonl,mac_load.txt,mac_machine.txt,cost_*.json}
set -u
D=$(cd "$(dirname "$0")" && pwd); cd "$D"
C=~/jru/stage2_1113/speed13; mkdir -p $C
PY42=~/jru/venvs/py-42404f6/bin/python; PY23=~/jru/venvs/py-rust023/bin/python
OLD=~/jru/pre-rust-port; NEW=~/jru/port
{ date; uptime; sysctl -n machdep.cpu.brand_string; ps -Ao pcpu,comm -r | head -8; } > $C/mac_load.txt
(cd $NEW && OMP_NUM_THREADS=1 $PY23 scripts/machine.py) > $C/mac_machine.txt 2>&1
: > $C/mac.jsonl
for rep in 1 2 3; do
  for k in run07 run10 legacy; do
    OMP_NUM_THREADS=1 $PY42 -I bench_speed2.py $OLD $k 20000 $rep >> $C/mac.jsonl
    OMP_NUM_THREADS=1 $PY23 -I bench_speed2.py $NEW $k 20000 $rep >> $C/mac.jsonl
  done
  { echo "after rep $rep"; date; uptime; ps -Ao pcpu,comm -r | head -5; } >> $C/mac_load.txt
done
for k in run07 run10 legacy; do
  OMP_NUM_THREADS=1 $PY42 -I bench_speed2.py $OLD $k 5000 0 cost $C/cost_py_$k.json >> $C/mac_cost.jsonl
  OMP_NUM_THREADS=1 $PY23 -I bench_speed2.py $NEW $k 5000 0 cost $C/cost_rs_$k.json >> $C/mac_cost.jsonl
done
{ echo after; date; uptime; } >> $C/mac_load.txt
echo done
