#!/bin/bash
# Stage 0 (iv) deck_value PROTOTYPE batch: Python dump then Rust compare, one process at a time, 1 core.
set -u; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; H=$(dirname "$(readlink -f "$0")"); O=$H/out; mkdir -p "$O"
PY=~/.cache/jdvenvs/py-42404f6/bin/python; RS=~/.cache/jdvenvs/py-rust023/bin/python; W=/tmp/jru/wb
run() { s=$1; m=$2
  [ -f "$O/dv${s}_$m.jsonl" ] || $PY -I "$H/dv_py.py" $W/w$s.jsonl "$O/dv${s}_$m.jsonl" $m 16 > "$O/dv${s}_$m.py.log" 2>&1 || { echo "$s $m PY FAIL"; tail -3 "$O/dv${s}_$m.py.log"; return; }
  $RS -I "$H/dv_rs.py" "$O/dv${s}_$m.jsonl" > "$O/dv${s}_$m.rs.txt" 2>&1 || { echo "$s $m RS FAIL"; tail -3 "$O/dv${s}_$m.rs.txt"; return; }
  echo "== $s $m: $(tail -1 "$O/dv${s}_$m.py.log") | $(grep ^TOTAL "$O/dv${s}_$m.rs.txt")"; }
for a in "$@"; do run ${a%:*} ${a#*:}; done
