#!/bin/bash
# slot01 seed 1: clone slot01_s1, its readouts 2 and 4, and the readout-6 clone slot01both_s1, 1 core beside the teacher01
# lookahead failure analysis. The gate panel (plain rows, A + C vs run07_s1) is a separate unit, started after the owner's
# answer on the slot-map residuals (campaign log 28 Oct).
cd /home/lostcase/personal_projects/balatro_rl
P=.balatro/bin/python
stamp() { echo "$(date -u +%FT%TZ) $*" >> logs/slot01_s1_clones.log; }
stamp "start"
$P scripts/train_bc.py --data runs/teacher01_data --policy slot --epochs 70 --lr 3e-3 --keep-best --seed 1 --out runs/slot01_s1 > logs/slot01_s1.log 2>&1; stamp "clone exit $?"
$P scripts/agreement_readout.py --run runs/slot01_s1 --data runs/teacher01_data --out data/slot01/agreement_slot01_s1.json > logs/slot01_s1_agreement.log 2>&1; stamp "readout 2 exit $?"
$P scripts/diagnose_hand_play.py --model runs/slot01_s1/final.zip --discard-menu --actions 640 --seeds 50 --out data/jackdaw_ca0c061/hand_play_slot01/slot01_s1.csv > notes/decisions/hand_play_ca0c061_slot01_s1.txt 2>&1; stamp "readout 4 exit $?"
$P scripts/train_bc.py --data runs/teacher01_data runs/teacher01_data2 --policy slot --epochs 70 --lr 3e-3 --keep-best --seed 1 --out runs/slot01both_s1 > logs/slot01both_s1.log 2>&1; stamp "readout 6 clone exit $?"
stamp "done"
