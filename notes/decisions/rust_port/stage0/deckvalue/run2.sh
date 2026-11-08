#!/bin/bash
# Stage 0 (iv) deck_value round 2 PROTOTYPE grid: Python dump then Rust compare per case, one process at a time, 1 core.
set -u; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; H=$(dirname "$(readlink -f "$0")"); O=$H/out2; mkdir -p "$O"
PY=~/.cache/jdvenvs/py-42404f6/bin/python; RS=~/.cache/jdvenvs/py-rust023/bin/python; W=/tmp/jru/wb/w700103.jsonl
grid() { lo=$1; two=$2; for pc in $(seq $lo 51); do s=$(( pc+1 > 8 ? pc+1 : 8 )); echo -n "$pc:$s "
  if [ "$two" = 1 ]; then b=$(( s+9 > 52 ? 52 : s+9 )); [ $b != $s ] && echo -n "$pc:$b "; fi; done; }
run() { c=$1; shift
  taskset -c 4 $PY -I "$H/dv2_py.py" $W "$O/$c.jsonl" $c "$@" > "$O/$c.py.log" 2>&1 || { echo "$c PY FAIL"; tail -3 "$O/$c.py.log"; return; }
  taskset -c 4 $RS -I "$H/dv2_rs.py" "$O/$c.jsonl" > "$O/$c.rs.txt" 2>&1 || { echo "$c RS FAIL"; tail -3 "$O/$c.rs.txt"; return; }
  echo "== $c: $(tail -1 "$O/$c.py.log") | $(grep ^TOTAL "$O/$c.rs.txt")"; }
run license_chariot 15:16 15:17 15:18
run license_empress 14:16 14:17 14:18 15:17 15:18
run steel_chariot $(grid 0 1)
run stone_tower $(grid 0 1)
run steel_death $(grid 1 0)
run stone_death $(grid 1 0)
