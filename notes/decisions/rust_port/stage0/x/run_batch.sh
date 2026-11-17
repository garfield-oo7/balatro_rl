#!/bin/bash
# Stage 0 (x) PROTOTYPE batch: walk seeds x boards, N samples each; Python side then Rust side, one core.
# Usage: run_batch.sh N [r2|r3] (round 1 by default: dumps and logs in x/out/nN/, files seq<seed>.*;
#                               r2: the round-2 boards of report_r2.md, files seq<seed>_<variant>.*;
#                               r3: the round-3 context-reader boards of report_r3.md, files seq<seed>_r3.*)
# Extra arguments after r2 are passed to seq_rs.py (e.g. nothing; controls go through S0X_CONTROL).
set -u; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; H=$(dirname "$(readlink -f "$0")"); N=${1:-4}; R=${2:-r1}; O=$H/out/n$N; mkdir -p "$O"
PY=~/.cache/jdvenvs/py-42404f6/bin/python; RS=~/.cache/jdvenvs/py-rust023/bin/python
R1='700103 rich scaling,round_end_a
700104 plain bull_plain,round_end_b,counters
700105 rich bull_rich,levels_scaling
700106 plain high_early,random
700107 rich rental_money,held_mime'
R2='700103 readers16 blue,steel,stone,erosion,license,readers_all,readers_scaling
700105 readers16 vamp_steel,vamp_stone,vamp_license,midas_steel,changed_all
700107 readers15 midas_license,license,changed_all
700104 sixth sixth,sixth_vamp
700106 cloud9 cloud9_glass,cloud9_glassjoker
700105 license16 license_hand16'
B3=r3_empty,stencil,swash_egg,swash_ctrl,swash_gift,gift_ctrl,abstract,abstract_ctrl,stencil_gros,stencil_gros_ctrl,throwback,fortune,loyalty_fires,loyalty_early,loyalty_late,card_sharp,combined,bp_bs,bp_bs_ctrl,bp_stencil,bp_stencil_ctrl
R3="700103 r3 $B3
700104 r3 $B3
700105 r3 $B3
700106 r3 $B3
700107 r3 $B3"
if [ "$R" = r2 ]; then LIST=$R2; elif [ "$R" = r3 ]; then LIST=$R3; else LIST=$R1; fi
while read -r seed variant boards; do
  if [ "$R" != r1 ]; then F=$O/seq${seed}_$variant; else F=$O/seq$seed; fi
  $PY -I "$H/seq_py.py" /tmp/jru/wb/w$seed.jsonl "$F.jsonl" "$N" "$variant" "$boards" > "$F.py.log" 2>&1 || { echo "$seed PY FAIL"; tail -3 "$F.py.log"; continue; }
  $RS -I "$H/seq_rs.py" "$F.jsonl" --diffs > "$F.rs.log" 2>&1 || { echo "$seed RS FAIL"; tail -5 "$F.rs.log"; continue; }
  echo "== $seed $variant"; cat "$F.py.log"; cat "$F.rs.log"
done <<<"$LIST"
