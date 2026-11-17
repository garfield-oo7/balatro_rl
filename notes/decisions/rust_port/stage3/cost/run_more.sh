#!/usr/bin/env bash
# Second pass: more C2 and C3 games (the first pass's C2 seed and two C3 seeds ended before any shop). Core 4.
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1
P=~/.cache/jdvenvs/py-42404f6/bin/python
timeout 1200 taskset -c 4 $P -I count_py.py greedy C2 790032 4 greedy_C2.json > greedy_C2.log 2>&1
timeout 900  taskset -c 4 $P -I count_py.py greedy C3 790024 4 greedy_C3b.json > greedy_C3b.log 2>&1
echo done > MOREDONE
