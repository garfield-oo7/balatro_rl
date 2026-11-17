#!/bin/bash
# readers/ PROTOTYPE: shop C stage-1 reader boards (sb_py/sb_rs) on walk shop states, both variants, 32 samples.
# One process at a time, 1 core (taskset -c 3). Usage: run_sb.sh SEED...
set -u; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; H=$(dirname "$(readlink -f "$0")"); O=$H/out; mkdir -p "$O"
PY=~/.cache/jdvenvs/py-42404f6/bin/python; RS=~/.cache/jdvenvs/py-rust023/bin/python
for s in "$@"; do for v in full thin; do
  taskset -c 3 $PY -I "$H/sb_py.py" /tmp/jru/wb/w$s.jsonl "$O/sb${s}_$v.jsonl" 32 $v > "$O/sb${s}_$v.py.log" 2>&1 || { echo "$s $v PY FAIL"; tail -3 "$O/sb${s}_$v.py.log"; continue; }
  taskset -c 3 $RS -I "$H/sb_rs.py" "$O/sb${s}_$v.jsonl" > "$O/sb${s}_$v.rs.log" 2>&1
  echo "== $s $v: $(grep -c EXACT "$O/sb${s}_$v.rs.log") exact boards, $(grep -c MISMATCH "$O/sb${s}_$v.rs.log") mismatch; $(tail -1 "$O/sb${s}_$v.rs.log")"
done; done
