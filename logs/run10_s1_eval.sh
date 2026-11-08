#!/bin/bash
cd /home/lostcase/personal_projects/balatro_rl
P=.balatro/bin/python
stamp() { echo "$(date -u +%FT%TZ) $*"; }
stamp "start plain rows run10_s1"
$P scripts/reevaluate.py --agents run10_s1 run10_s1@2M --workers 2 --note "run10 (discard menu, 640 actions, seed in prefix), own shop, greedy" > logs/reevaluate_run10_s1.log 2>&1; stamp "plain exit $?"
stamp "start +C panel run10_s1"
$P scripts/scripted_shop.py --run run10 --models run10_s1 --arms A C --versus run07 --record --workers 2 --entry "entry 32" --out runs/run10_s1_shopC_panel > logs/shop_panel_run10_s1.log 2>&1; stamp "+C exit $?"
