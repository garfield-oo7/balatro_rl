#!/bin/bash
# Stage 0 (iv) deck_value round 2 PROTOTYPE: float enumeration, flip prediction, and the constructed combo boards
# (Stone Joker infeasible + Steel Joker feasible, k Steel kept out of the hand), with and without Abstract Joker left of
# the readers; then per-permutation best check and the Stuntman surrogate check. Writes out2c/. One process, 1 core.
set -u; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; H=$(dirname "$(readlink -f "$0")"); O=$H/out2c; mkdir -p "$O"
PY=~/.cache/jdvenvs/py-42404f6/bin/python; RS=~/.cache/jdvenvs/py-rust023/bin/python; W=/tmp/jru/wb/w700103.jsonl
T="taskset -c 4"
$T python3 -I "$H/float_check2.py" 500 > "$O/float_check2.txt"
$T python3 -I "$H/flip_predict.py" > "$O/flip_predict.txt"
S0DV2_NPERM=64 $T $PY -I "$H/dv2x_py.py" $W "$O/combo_tower.jsonl" combo_tower 17:18:1 18:19:1 18:19:2 18:19:3 18:19:4 18:19:5 18:24:1 18:24:3 > "$O/combo_tower.py.log" 2>&1
$T $RS -I "$H/dv2_rs.py" "$O/combo_tower.jsonl" > "$O/combo_tower.rs.txt" 2>&1
S0DV2_JOKERS_FIRST=j_abstract S0DV2_NPERM=64 $T $PY -I "$H/dv2x_py.py" $W "$O/combo_tower_abs.jsonl" combo_tower 17:18:2 18:19:2 18:19:9 18:19:1 18:24:2 > "$O/combo_tower_abs.py.log" 2>&1
$T $RS -I "$H/dv2_rs.py" "$O/combo_tower_abs.jsonl" > "$O/combo_tower_abs.rs.txt" 2>&1
$T $RS -I "$H/dv2_best.py" "$O/combo_tower_abs.jsonl" > "$O/combo_tower_abs.best.txt" 2>&1
$T $RS -I "$H/surrogate.py" "$O/combo_tower_abs.jsonl" > "$O/combo_tower_abs.surrogate.txt" 2>&1
for f in combo_tower combo_tower_abs; do echo "== $f: $(tail -n 1 $O/$f.py.log) | $(grep ^TOTAL $O/$f.rs.txt)"; done
grep -h "combo_tower 18 19" "$O/combo_tower_abs.rs.txt" | head -1
