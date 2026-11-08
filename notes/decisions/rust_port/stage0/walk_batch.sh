#!/bin/bash
# Stage 0 converter walks: seeds $1..$2 (non-panel), Python then Rust side, 1 core. Output dir $3.
set -u; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
H=$(dirname "$(readlink -f "$0")"); mkdir -p "$3"
for s in $(seq "$1" "$2"); do
  ~/.cache/jdvenvs/py-42404f6/bin/python -I "$H/walk_py.py" "$s" "$3/w$s.jsonl" 400 > "$3/w$s.py.log" 2>&1
  ~/.cache/jdvenvs/py-rust023/bin/python -I "$H/walk_rs.py" "$3/w$s.jsonl" --quiet > "$3/w$s.rs.log" 2>&1
  tail -1 "$3/w$s.py.log"; grep SUMMARY "$3/w$s.rs.log"
done
