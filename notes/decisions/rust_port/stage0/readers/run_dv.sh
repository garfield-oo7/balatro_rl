#!/bin/bash
# readers/ PROTOTYPE: the 8 extra Tarot kinds on deck_value boards, one process at a time, 1 core (taskset -c 3).
set -u; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; H=$(dirname "$(readlink -f "$0")"); O=$H/out; mkdir -p "$O"
PY=~/.cache/jdvenvs/py-42404f6/bin/python; RS=~/.cache/jdvenvs/py-rust023/bin/python; W=/tmp/jru/wb
for s in "$@"; do
  taskset -c 3 $PY -I "$H/dv_py.py" $W/w$s.jsonl "$O/dv${s}_more.jsonl" main 16 > "$O/dv${s}_more.py.log" 2>&1 || { echo "$s PY FAIL"; tail -3 "$O/dv${s}_more.py.log"; continue; }
  taskset -c 3 $RS -I "$H/dv_rs.py" "$O/dv${s}_more.jsonl" > "$O/dv${s}_more.rs.txt" 2>&1 || { echo "$s RS FAIL"; tail -3 "$O/dv${s}_more.rs.txt"; continue; }
  echo "== $s: $(tail -1 "$O/dv${s}_more.py.log") | $(grep ^TOTAL "$O/dv${s}_more.rs.txt")"
done
