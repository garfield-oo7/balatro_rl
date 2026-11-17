#!/bin/bash
# readers/ PROTOTYPE: lookahead (swap) and discard-menu (swap + low) reader groups, then the debuff fixture. 1 core.
set -u; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; H=$(dirname "$(readlink -f "$0")"); O=$H/out; mkdir -p "$O"
PY=~/.cache/jdvenvs/py-42404f6/bin/python; RS=~/.cache/jdvenvs/py-rust023/bin/python; W=/tmp/jru/wb
WALKS="$W/w700103.jsonl $W/w700104.jsonl $W/w700105.jsonl $W/w700106.jsonl $W/w700107.jsonl $W/w700108.jsonl"
taskset -c 3 $PY -I "$H/swap_py.py" "$O/swap_look.jsonl" 128 $WALKS > "$O/swap_look.py.log" 2>&1 && taskset -c 3 $RS -I "$H/swap_rs.py" "$O/swap_look.jsonl" > "$O/swap_look.rs.txt" 2>&1
echo "lookahead: $(tail -1 "$O/swap_look.py.log")"
S0IV_MODE=discard taskset -c 3 $PY -I "$H/swap_py.py" "$O/swap_disc.jsonl" 144 $WALKS > "$O/swap_disc.py.log" 2>&1 && taskset -c 3 $RS -I "$H/swap_rs.py" "$O/swap_disc.jsonl" > "$O/swap_disc.rs.txt" 2>&1
echo "discard: $(tail -1 "$O/swap_disc.py.log")"
taskset -c 3 $PY -I "$H/debuff_py.py" "$O/debuff.jsonl" 2 $W/w700103.jsonl $W/w700104.jsonl $W/w700105.jsonl > "$O/debuff.py.log" 2>&1 && taskset -c 3 $RS -I "$H/debuff_rs.py" "$O/debuff.jsonl" > "$O/debuff.rs.txt" 2>&1
echo "debuff: $(tail -1 "$O/debuff.py.log")"
