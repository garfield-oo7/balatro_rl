#!/bin/bash
# slot01 post-hoc readout (trail review flag 1): the amended baseline recipe (teacher01 amendment 1) on seeds 2 and 3, so the head
# is compared with the recipe it was added to on three seeds. Clones at 1 core now; panels after unit slot01-failure ends.
cd /home/lostcase/personal_projects/balatro_rl
P=.balatro/bin/python
stamp() { echo "$(date -u +%FT%TZ) $*" >> logs/slot01_bca23.log; }
stamp "start"
for k in 2 3; do
  $P scripts/train_bc.py --data runs/teacher01_data --epochs 70 --lr 3e-3 --keep-best --seed $k --torch-threads 1 --out runs/teacher01bca_s$k > logs/teacher01bca_s$k.log 2>&1; stamp "clone s$k exit $?"
  $P scripts/agreement_readout.py --run runs/teacher01bca_s$k --data runs/teacher01_data --out data/slot01/agreement_teacher01bca_s$k.json > /dev/null 2>&1; stamp "readout 2 s$k exit $?"
done
while systemctl --user is-active --quiet slot01-failure; do sleep 60; done; stamp "slot01-failure ended"
$P scripts/reevaluate.py --agents teacher01bca_s2 teacher01bca_s3 --workers 6 --note "teacher01 amendment 1 recipe, seeds 2 and 3 (slot01 post-hoc baseline), own shop, greedy" > logs/reevaluate_teacher01bca_s23.log 2>&1; stamp "plain exit $?"
$P scripts/scripted_shop.py --run teacher01bca --models teacher01bca_s2 teacher01bca_s3 --arms A C --versus run07 --record --workers 6 --entry "entry 34" --out runs/teacher01bca_s23_shopC_panel > logs/shop_panel_teacher01bca_s23.log 2>&1; stamp "+C exit $?"
stamp "done"
