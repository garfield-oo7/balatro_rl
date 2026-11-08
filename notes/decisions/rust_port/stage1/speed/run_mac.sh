#!/bin/bash
# Mac column (one process at a time; macOS has no taskset). Run on the Mac from ~/jru/speed. Output: mac.jsonl, mac_load.txt
set -u
cd ~/jru/speed
PY42=~/jru/venvs/py-42404f6/bin/python; PY23=~/jru/venvs/py-rust023/bin/python
OLD=~/jru/pre-rust-port; NEW=~/jru/speed/new
{ date; uptime; sysctl -n machdep.cpu.brand_string; ps -Ao pcpu,comm -r | head -8; } > mac_load.txt
(cd $NEW && OMP_NUM_THREADS=1 $PY23 scripts/machine.py) > mac_machine.txt 2>&1
: > mac.jsonl
for rep in 1 2 3; do
  for cfg in "500 218" "640 218" "500 200"; do
    OMP_NUM_THREADS=1 $PY42 -I bench_speed.py $OLD plain $cfg 20000 $rep >> mac.jsonl
    OMP_NUM_THREADS=1 $PY23 -I bench_speed.py $NEW plain $cfg 20000 $rep >> mac.jsonl
  done
  OMP_NUM_THREADS=1 $PY23 -I bench_speed.py $NEW fast 0 0 20000 $rep >> mac.jsonl
  OMP_NUM_THREADS=1 $PY23 -I bench_speed.py $NEW fast 0 0 200000 $rep >> mac.jsonl
done
{ echo after; date; uptime; } >> mac_load.txt
echo done
