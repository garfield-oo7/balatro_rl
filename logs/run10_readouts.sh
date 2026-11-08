#!/bin/bash
# run10 pre-registered secondary readouts and run09 arm B's unfinished board-matched pass (owner decision 24 Oct:
# run all, in order). Starts when both run10 trainings have final.zip and the eval queue unit has finished.
# Lane 1 (3 workers): arm B board-matched (resumes from runs/board_matched_run09m), then run10 board-matched.
# Lane 2 (2 workers): run10@2M + shop C panel, hand-play diagnostics (50 seeds each), run10 failure analysis.
# Every step writes its own log; each step is resumable or short, so a restart reruns this script as is.
cd /home/lostcase/personal_projects/balatro_rl
P=.balatro/bin/python
stamp() { echo "$(date -u +%FT%TZ) $*"; }
until [ -f runs/run10_s5/final.zip ] && [ -f runs/run10_s6/final.zip ] && ! systemctl --user is-active -q run10-eval-queue; do sleep 120; done
stamp "start readouts"
(
  stamp "lane1 start arm B board-matched (resume)"
  $P scripts/board_matched.py --fatal run07 --players run09m run07 --workers 3 --out data/jackdaw_ca0c061/board_matched_run09m --ckpt runs/board_matched_run09m > logs/board_matched_run09m.resume.log 2>&1; stamp "lane1 arm B board-matched exit $?"
  stamp "lane1 start run10 board-matched"
  $P scripts/board_matched.py --fatal run07 --players run10 run07 --workers 3 --out data/jackdaw_ca0c061/board_matched_run10 --ckpt runs/board_matched_run10 > logs/board_matched_run10.log 2>&1; stamp "lane1 run10 board-matched exit $?"
) &
(
  stamp "lane2 start run10@2M + C panel"
  $P scripts/scripted_shop.py --run run10@2M --arms A C --versus run07 --record --workers 2 --entry "entry 32" --out runs/run10_2M_shopC_panel > logs/shop_panel_run10_2M.log 2>&1; stamp "lane2 2M+C exit $?"
  for k in 1 3 4 5 6; do
    $P scripts/diagnose_hand_play.py --model runs/run10_s$k/final.zip --seeds 50 --discard-menu --actions 640 --out data/jackdaw_ca0c061/hand_play/run10_s$k.csv > notes/decisions/hand_play_ca0c061_run10_s$k.txt 2>&1 &
    if [ $k = 3 ] || [ $k = 5 ] || [ $k = 6 ]; then wait; fi
  done
  wait; stamp "lane2 diagnostics done"
  stamp "lane2 start run10 failure analysis"
  $P scripts/failure_analysis.py --run run10 --workers 2 > logs/failure_analysis_run10.log 2>&1; stamp "lane2 run10 failure analysis exit $?"
) &
wait
stamp "all readouts done"
