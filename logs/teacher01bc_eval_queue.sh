#!/bin/bash
# teacher01 readout 1 (pre-DAgger students): plain rows, then the A + C panel; sequential (both rewrite data/jackdaw_ca0c061/*.csv)
cd /home/lostcase/personal_projects/balatro_rl
P=.balatro/bin/python
stamp() { echo "$(date -u +%FT%TZ) $*" >> logs/teacher01bc_eval_queue.log; }
stamp "start"
$P scripts/reevaluate.py --agents teacher01bc_s1 teacher01bc_s2 teacher01bc_s3 --workers 6 --note "teacher01 pre-DAgger clones (run10 encoding), own shop, greedy" > logs/reevaluate_teacher01bc.log 2>&1; stamp "plain exit $?"
$P scripts/scripted_shop.py --run teacher01bc --models teacher01bc_s1 teacher01bc_s2 teacher01bc_s3 --arms A C --versus run07 --record --workers 6 --entry "entry 33" --out runs/teacher01bc_shopC_panel > logs/shop_panel_teacher01bc.log 2>&1; stamp "+C exit $?"
