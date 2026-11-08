#!/bin/bash
# gapw01 seed-1 panel gate (pre-registration "Gates on seed 1", gate 2), 6 workers, one job at a time
# (reevaluate and scripted_shop --record both rewrite data/): plain rows, then A + C panel of gapw01_s1 vs slot01.
cd /home/lostcase/personal_projects/balatro_rl
P=.balatro/bin/python
stamp() { echo "$(date -u +%FT%TZ) $*" >> logs/gapw01_s1_gate.log; }
stamp "start"
$P scripts/reevaluate.py --agents gapw01_s1 --workers 6 --note "gapw01 gap-weighted kind clone, own shop, greedy" > logs/reevaluate_gapw01_s1.log 2>&1; stamp "plain exit $?"
$P scripts/scripted_shop.py --run gapw01 --models gapw01_s1 --arms A C --versus slot01 --record --workers 6 --entry "entry 35" --out runs/gapw01_s1_shopC_panel > logs/shop_panel_gapw01_s1.log 2>&1; stamp "+C exit $?"
stamp "done"
