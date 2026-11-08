#!/bin/bash
# arm B (run09m) open secondary readouts from the run09 pre-registration, run one after another beside training
cd /home/lostcase/personal_projects/balatro_rl
P=.balatro/bin/python
stamp() { echo "$(date -u +%FT%TZ) $*"; }
stamp "start 2M+C panel"
$P scripts/scripted_shop.py --run run09m@2M --arms A C --versus run07 --record --workers 3 --entry "entry 31" --out runs/run09m_2M_shopC_panel > logs/shop_panel_run09m_2M.log 2>&1; stamp "2M+C exit $?"
stamp "start failure analysis"
$P scripts/failure_analysis.py --run run09m --workers 3 > logs/failure_analysis_run09m.log 2>&1; stamp "failure analysis exit $?"
stamp "start board-matched forward (run07 fatal blinds, players run09m and run07)"
$P scripts/board_matched.py --fatal run07 --players run09m run07 --workers 3 --out data/jackdaw_ca0c061/board_matched_run09m --ckpt runs/board_matched_run09m > logs/board_matched_run09m.log 2>&1; stamp "board-matched exit $?"
