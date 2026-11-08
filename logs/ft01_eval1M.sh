#!/bin/bash
# ft01 1M evaluation (frozen pre-registration): one data-CSV writer at a time, 6 workers in all.
# 1 plain rows; 2 + C panel of the 1M checkpoints vs gapw01; 3 + C panel of s2, s3 @500k; 4 readouts in parallel:
# failure analysis of ft01_s1@1M + C (4 workers), batch-2 agreement (1 core), five-card discards (1 core).
cd /home/lostcase/personal_projects/balatro_rl
P=.balatro/bin/python
stamp() { echo "$(date -u +%FT%TZ) $*"; }
stamp "free: $(free -m | awk '/^Mem:/ {print $7}') MB available"
$P scripts/reevaluate.py --agents ft01_s1@1M ft01_s2@1M ft01_s3@1M ft01_s2@500k ft01_s3@500k --workers 6 --note "ft01 (PPO fine-tune of gapw01 with shop C in the loop), own shop, greedy" > logs/reevaluate_ft01_1M.log 2>&1; stamp "plain rows exit $?"
$P scripts/scripted_shop.py --run ft01@1M --arms A C --versus gapw01 --record --workers 6 --entry "entry 36" --out runs/ft01_1M_shopC_panel > logs/shop_panel_ft01_1M.log 2>&1; stamp "+C 1M exit $?"
$P scripts/scripted_shop.py --run ft01@500k --models ft01_s2@500k ft01_s3@500k --arms A C --versus gapw01 --record --workers 6 --entry "entry 36" --out runs/ft01_500k_s23_shopC_panel > logs/shop_panel_ft01_500k_s23.log 2>&1; stamp "+C 500k s2 s3 exit $?"
( $P scripts/failure_analysis.py --run ft01@1M --models ft01_s1@1M --workers 4 > logs/failure_ft01_s1.log 2>&1; stamp "failure analysis s1 exit $?" ) &
( for K in 1 2 3; do for T in 500000:500k 1000000:1M; do s=${T%%:*}; t=${T##*:}
    $P scripts/agreement_readout.py --run runs/gapw01_s$K --model runs/ft01_s$K/ckpt/ppo_${s}_steps.zip --eval-data runs/teacher01_data2 --out data/ft01/batch2_ft01_s${K}_$t.json > /dev/null 2>&1; stamp "batch2 s$K@$t exit $?"
  done; done ) &
( for K in 1 2 3; do
    $P scripts/diagnose_hand_play.py --model runs/ft01_s$K/ckpt/ppo_1000000_steps.zip --discard-menu --actions 640 --seeds 50 --out data/jackdaw_ca0c061/hand_play_ft01/ft01_s$K.csv > notes/decisions/hand_play_ca0c061_ft01_s$K.txt 2>&1; stamp "hand play s$K exit $?"
  done ) &
wait
stamp "ft01 1M evaluation done"
