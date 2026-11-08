#!/bin/bash
# Stage 0 (x) PROTOTYPE batch: 5 walk seeds x 2 boards, N samples each; Python side then Rust side, one core.
# Usage: run_batch.sh N   (dumps and logs in x/out/nN/)
set -u; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; H=$(dirname "$(readlink -f "$0")"); N=${1:-4}; O=$H/out/n$N; mkdir -p "$O"
PY=~/.cache/jdvenvs/py-42404f6/bin/python; RS=~/.cache/jdvenvs/py-rust023/bin/python
while read -r seed variant boards; do
  $PY -I "$H/seq_py.py" /tmp/jru/wb/w$seed.jsonl "$O/seq$seed.jsonl" "$N" "$variant" "$boards" > "$O/seq$seed.py.log" 2>&1 || { echo "$seed PY FAIL"; tail -3 "$O/seq$seed.py.log"; continue; }
  $RS -I "$H/seq_rs.py" "$O/seq$seed.jsonl" --diffs > "$O/seq$seed.rs.log" 2>&1 || { echo "$seed RS FAIL"; tail -5 "$O/seq$seed.rs.log"; continue; }
  echo "== $seed $variant"; cat "$O/seq$seed.py.log"; cat "$O/seq$seed.rs.log"
done <<'LIST'
700103 rich scaling,round_end_a
700104 plain bull_plain,round_end_b,counters
700105 rich bull_rich,levels_scaling
700106 plain high_early,random
700107 rich rental_money,held_mime
LIST
