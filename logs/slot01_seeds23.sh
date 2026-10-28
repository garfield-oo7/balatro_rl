#!/bin/bash
# slot01 seeds 2 and 3 (advisor decision at the seed-1 gate): clones at 1 core beside the seed-1 readout unit, readouts 2 and 4;
# then, once unit slot01-s1-gate has ended, each seed's plain rows and A + C panel vs run07 (sequential: both rewrite data/).
cd /home/lostcase/personal_projects/balatro_rl
P=.balatro/bin/python
stamp() { echo "$(date -u +%FT%TZ) $*" >> logs/slot01_seeds23.log; }
stamp "start"
for k in 2 3; do
  $P scripts/train_bc.py --data runs/teacher01_data --policy slot --epochs 70 --lr 3e-3 --keep-best --seed $k --torch-threads 1 --out runs/slot01_s$k > logs/slot01_s$k.log 2>&1; stamp "clone s$k exit $?"
  $P scripts/agreement_readout.py --run runs/slot01_s$k --data runs/teacher01_data --out data/slot01/agreement_slot01_s$k.json > logs/slot01_s${k}_agreement.log 2>&1; stamp "readout 2 s$k exit $?"
  $P scripts/agreement_readout.py --run runs/teacher01bc_s$k --data runs/teacher01_data --out data/slot01/agreement_teacher01bc_s$k.json > /dev/null 2>&1; stamp "readout 2 baseline s$k exit $?"
  $P scripts/diagnose_hand_play.py --model runs/slot01_s$k/final.zip --discard-menu --actions 640 --seeds 50 --out data/jackdaw_ca0c061/hand_play_slot01/slot01_s$k.csv > notes/decisions/hand_play_ca0c061_slot01_s$k.txt 2>&1; stamp "readout 4 s$k exit $?"
done
while systemctl --user is-active --quiet slot01-s1-gate; do sleep 60; done; stamp "slot01-s1-gate ended"
$P scripts/reevaluate.py --agents slot01_s2 slot01_s3 --workers 6 --note "slot01 per-slot head clones, own shop, greedy" > logs/reevaluate_slot01_s23.log 2>&1; stamp "plain exit $?"
$P scripts/scripted_shop.py --run slot01 --models slot01_s2 slot01_s3 --arms A C --versus run07 --record --workers 6 --entry "entry 34" --out runs/slot01_s23_shopC_panel > logs/shop_panel_slot01_s23.log 2>&1; stamp "+C exit $?"
stamp "done"
