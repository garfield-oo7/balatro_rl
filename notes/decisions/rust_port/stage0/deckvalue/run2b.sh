#!/bin/bash
# Stage 0 (iv) deck_value round 2 PROTOTYPE grid, leaner second part (run2.sh was stopped at steel_chariot pc 30 for time;
# its output is out2/steel_chariot_a.*). One process at a time, 1 core.
set -u; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; H=$(dirname "$(readlink -f "$0")"); O=$H/out2; mkdir -p "$O"
PY=~/.cache/jdvenvs/py-42404f6/bin/python; RS=~/.cache/jdvenvs/py-rust023/bin/python; W=/tmp/jru/wb/w700103.jsonl
mn() { for pc in "$@"; do s=$(( pc+1 > 8 ? pc+1 : 8 )); echo -n "$pc:$s "; done; }
two() { for pc in "$@"; do s=$(( pc+1 > 8 ? pc+1 : 8 )); echo -n "$pc:$s $pc:$(( s+9 > 52 ? 52 : s+9 )) "; done; }
run() { c=$1; n=$2; shift 2
  taskset -c 4 $PY -I "$H/dv2_py.py" $W "$O/$n.jsonl" $c "$@" > "$O/$n.py.log" 2>&1 || { echo "$n PY FAIL"; tail -3 "$O/$n.py.log"; return; }
  taskset -c 4 $RS -I "$H/dv2_rs.py" "$O/$n.jsonl" > "$O/$n.rs.txt" 2>&1 || { echo "$n RS FAIL"; tail -3 "$O/$n.rs.txt"; return; }
  echo "== $n: $(tail -1 "$O/$n.py.log") | $(grep ^TOTAL "$O/$n.rs.txt")"; }
run stone_tower stone_tower $(two $(seq 0 20)) $(mn $(seq 21 51))
run steel_chariot steel_chariot_b $(mn $(seq 31 51)) 37:47 38:48
run steel_death steel_death $(mn $(seq 1 20) 37 38 51)
run stone_death stone_death $(mn $(seq 1 20) 37 38 51)
echo RUN2B_DONE
