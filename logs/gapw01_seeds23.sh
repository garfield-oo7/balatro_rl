#!/bin/bash
# gapw01 seeds 2 and 3 (LAMBDA 45, frozen amendment row) and seed-1 failure analysis (readout 2).
# Phase 1, in parallel: clones s2, s3 at 1 core each, and failure_analysis of gapw01_s1 + C on 4 workers (6 cores in all).
# Phase 2, one job at a time on 6 workers (reevaluate and scripted_shop --record both rewrite data/): plain rows and A + C
# panels of s2 then s3, versus slot01. Skips a clone whose final.zip exists.
cd /home/lostcase/personal_projects/balatro_rl
P=.balatro/bin/python
stamp() { echo "$(date -u +%FT%TZ) $*" >> logs/gapw01_seeds23.log; }
stamp "start"
for K in 2 3; do
  (
    R=runs/gapw01_s$K
    if [ ! -f $R/final.zip ]; then
      $P scripts/train_bc.py --data runs/teacher01_data --policy slot --lr 3e-3 --epochs 70 --keep-best --seed $K --torch-threads 1 \
        --gap-weight 45 --out $R > logs/gapw01_s$K.log 2>&1; stamp "clone s$K exit $?"
    fi
    $P scripts/agreement_readout.py --run $R --eval-data runs/teacher01_data2 --out data/gapw01/batch2_gapw01_s$K.json > /dev/null 2>&1; stamp "batch2 s$K exit $?"
    $P scripts/agreement_readout.py --run $R --data runs/teacher01_data --out data/gapw01/agreement_gapw01_s$K.json > /dev/null 2>&1; stamp "heldout s$K exit $?"
  ) &
done
( $P scripts/failure_analysis.py --run gapw01 --models gapw01_s1 --workers 4 > logs/failure_gapw01_s1.log 2>&1; stamp "failure analysis s1 exit $?" ) &
wait
for K in 2 3; do
  $P scripts/reevaluate.py --agents gapw01_s$K --workers 6 --note "gapw01 gap-weighted kind clone, own shop, greedy" > logs/reevaluate_gapw01_s$K.log 2>&1; stamp "plain s$K exit $?"
  $P scripts/scripted_shop.py --run gapw01 --models gapw01_s$K --arms A C --versus slot01 --record --workers 6 --entry "entry 35" --out runs/gapw01_s${K}_shopC_panel > logs/shop_panel_gapw01_s$K.log 2>&1; stamp "+C s$K exit $?"
done
stamp "done"
