#!/bin/bash
# gapw01 readout 4 (pre-registration): hand-play diagnostics on panel seeds 100000-100049, own shop, as slot01's readout 4.
cd /home/lostcase/personal_projects/balatro_rl
P=.balatro/bin/python
for k in 1 2 3; do
  $P scripts/diagnose_hand_play.py --model runs/gapw01_s$k/final.zip --discard-menu --actions 640 --seeds 50 --out data/jackdaw_ca0c061/hand_play_gapw01/gapw01_s$k.csv > notes/decisions/hand_play_ca0c061_gapw01_s$k.txt 2>&1 &
done
wait
