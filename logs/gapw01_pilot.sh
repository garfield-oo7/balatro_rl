#!/bin/bash
# gapw01 lambda pilot (pre-registration "Lambda pilot"): seed-1 clones at LAMBDA 5, 15, 45 in parallel, 1 core each,
# then each clone's batch-2 readout (the gate set) and held-out readout. Skips a clone whose final.zip exists.
cd /home/lostcase/personal_projects/balatro_rl
P=.balatro/bin/python
stamp() { echo "$(date -u +%FT%TZ) $*" >> logs/gapw01_pilot.log; }
stamp "start"
for L in "$@"; do
  (
    R=runs/gapw01_l${L}_s1
    if [ ! -f $R/final.zip ]; then
      $P scripts/train_bc.py --data runs/teacher01_data --policy slot --lr 3e-3 --epochs 70 --keep-best --seed 1 --torch-threads 1 \
        --gap-weight $L --out $R > logs/gapw01_l${L}_s1.log 2>&1; stamp "clone L=$L exit $?"
    fi
    $P scripts/agreement_readout.py --run $R --eval-data runs/teacher01_data2 --out data/gapw01/batch2_gapw01_l${L}_s1.json > /dev/null 2>&1; stamp "batch2 L=$L exit $?"
    $P scripts/agreement_readout.py --run $R --data runs/teacher01_data --out data/gapw01/agreement_gapw01_l${L}_s1.json > /dev/null 2>&1; stamp "heldout L=$L exit $?"
  ) &
done
wait
stamp "done"
