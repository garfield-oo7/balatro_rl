#!/bin/bash
cd /home/lostcase/personal_projects/balatro_rl
P=.balatro/bin/python
stamp() { echo "$(date -u +%FT%TZ) $*"; }
stamp "start plain rows run09_s1"
$P scripts/reevaluate.py --agents run09_s1 run09_s1@2M --workers 2 --note "run09 arm A (256x256 ReLU, lr 1e-4, amendment 1; single seed under amendment 2), own shop, greedy" > logs/reevaluate_run09_s1.log 2>&1; stamp "plain exit $?"
stamp "start +C panel run09_s1"
$P scripts/scripted_shop.py --run run09 --models run09_s1 --arms A C --versus run07 --record --workers 2 --entry "entry 31" --out runs/run09_s1_shopC_panel > logs/shop_panel_run09_s1.log 2>&1; stamp "+C exit $?"
