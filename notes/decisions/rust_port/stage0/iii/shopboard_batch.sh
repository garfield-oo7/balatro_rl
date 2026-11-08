#!/bin/bash
# Stage 0 (iii)/(iv): shop C stage-1 boards on several walk shop states, both variants, 32 samples. 1 core.
set -u; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; H=$(dirname "$(readlink -f "$0")"); O=$1; shift; mkdir -p "$O"
for s in "$@"; do for v in full thin; do
  ~/.cache/jdvenvs/py-42404f6/bin/python -I "$H/shopboard_py.py" /tmp/jru/wb/w$s.jsonl "$O/sb${s}_$v.jsonl" 32 $v > "$O/sb${s}_$v.py.log" 2>&1 || { echo "$s $v PY FAIL"; tail -3 "$O/sb${s}_$v.py.log"; continue; }
  ~/.cache/jdvenvs/py-rust023/bin/python -I "$H/shopboard_rs.py" "$O/sb${s}_$v.jsonl" > "$O/sb${s}_$v.rs.log" 2>&1
  echo "== $s $v: $(grep -c EXACT "$O/sb${s}_$v.rs.log") exact boards, $(grep -c MISMATCH "$O/sb${s}_$v.rs.log") mismatch; $(tail -1 "$O/sb${s}_$v.rs.log")"
done; done
