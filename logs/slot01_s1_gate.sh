#!/bin/bash
# slot01 seed-1 gate and seed-1 readouts, 6 workers, one job at a time (reevaluate and scripted_shop --record both rewrite data/):
# plain rows and A + C panel of slot01_s1 vs run07_s1 (the gate); readout 3 (teacher labels on slot01_s1's own panel states);
# readout 6 (slot01both_s1: plain rows, A + C panel).
cd /home/lostcase/personal_projects/balatro_rl
P=.balatro/bin/python
stamp() { echo "$(date -u +%FT%TZ) $*" >> logs/slot01_s1_gate.log; }
stamp "start"
$P scripts/reevaluate.py --agents slot01_s1 --workers 6 --note "slot01 per-slot head clone, own shop, greedy" > logs/reevaluate_slot01_s1.log 2>&1; stamp "plain exit $?"
$P scripts/scripted_shop.py --run slot01 --models slot01_s1 --arms A C --versus run07 --record --workers 6 --entry "entry 34" --out runs/slot01_s1_shopC_panel > logs/shop_panel_slot01_s1.log 2>&1; stamp "+C exit $?"
$P scripts/record_teacher.py --teacher lookahead --student runs/slot01_s1/final.zip --beta 0 --prefix EVAL --games 50 --first-seed 100000 --workers 6 --out runs/slot01_matched_s1 > logs/slot01_matched_s1.log 2>&1; stamp "readout 3 exit $?"
$P scripts/reevaluate.py --agents slot01both_s1 --workers 6 --note "slot01 readout 6: per-slot head cloned on both batches, own shop, greedy" > logs/reevaluate_slot01both_s1.log 2>&1; stamp "readout 6 plain exit $?"
$P scripts/scripted_shop.py --run slot01both --models slot01both_s1 --arms A C --versus run07 --record --workers 6 --entry "entry 34" --out runs/slot01both_s1_shopC_panel > logs/shop_panel_slot01both_s1.log 2>&1; stamp "readout 6 +C exit $?"
stamp "done"
