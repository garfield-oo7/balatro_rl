#!/usr/bin/env bash
# Stage 3 facts cost counts, 42404f6 side, one core (core 4), game seeds 790001+ (Stage 3 facts block).
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1
P=~/.cache/jdvenvs/py-42404f6/bin/python
timeout 900  taskset -c 4 $P -I count_py.py greedy C 790001 4 greedy_C.json > greedy_C.log 2>&1
timeout 1800 taskset -c 4 $P -I count_py.py lookahead C 790011 2 lookahead_C.json > lookahead_C.log 2>&1
timeout 900  taskset -c 4 $P -I count_py.py greedy C3 790021 3 greedy_C3.json > greedy_C3.log 2>&1
timeout 1200 taskset -c 4 $P -I count_py.py greedy C2 790031 1 greedy_C2.json > greedy_C2.log 2>&1
echo done > ALLDONE
