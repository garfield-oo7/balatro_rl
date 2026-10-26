#!/bin/bash
# teacher01 amendment 1 gate: amended seed-1 clone, then its plain rows, then its A + C panel against run07_s1 (sequential: both rewrite data/)
cd /home/lostcase/personal_projects/balatro_rl
P=.balatro/bin/python
stamp() { echo "$(date -u +%FT%TZ) $*" >> logs/teacher01bca_gate.log; }
stamp "start"
$P scripts/train_bc.py --data runs/teacher01_data --epochs 70 --lr 3e-3 --keep-best --seed 1 --out runs/teacher01bca_s1 > logs/teacher01bca_s1.log 2>&1; stamp "clone exit $?"
$P scripts/reevaluate.py --agents teacher01bca_s1 --workers 6 --note "teacher01 amendment 1 clone (lr 3e-3, 70 epochs, keep best), own shop, greedy" > logs/reevaluate_teacher01bca_s1.log 2>&1; stamp "plain exit $?"
$P scripts/scripted_shop.py --run teacher01bca --models teacher01bca_s1 --arms A C --versus run07 --record --workers 6 --entry "entry 33" --out runs/teacher01bca_s1_shopC_panel > logs/shop_panel_teacher01bca_s1.log 2>&1; stamp "+C exit $?"
