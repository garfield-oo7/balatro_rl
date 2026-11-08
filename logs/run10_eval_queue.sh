#!/bin/bash
# evaluate each remaining run10 seed when its final model exists (plain rows, then the shop C panel), one at a time
cd /home/lostcase/personal_projects/balatro_rl
P=.balatro/bin/python
stamp() { echo "$(date -u +%FT%TZ) $*"; }
left="5 6"
while [ -n "$left" ]; do
  for k in $left; do
    if [ -f runs/run10_s$k/final.zip ] && ! pgrep -f "run-name run10_s$k" >/dev/null; then
      stamp "start plain rows run10_s$k"
      $P scripts/reevaluate.py --agents run10_s$k run10_s$k@2M --workers 2 --note "run10 (discard menu, 640 actions, seed in prefix), own shop, greedy" > logs/reevaluate_run10_s$k.log 2>&1; stamp "plain run10_s$k exit $?"
      stamp "start +C panel run10_s$k"
      $P scripts/scripted_shop.py --run run10 --models run10_s$k --arms A C --versus run07 --record --workers 2 --entry "entry 32" --out runs/run10_s${k}_shopC_panel > logs/shop_panel_run10_s$k.log 2>&1; stamp "+C run10_s$k exit $?"
      left=$(echo $left | tr ' ' '\n' | grep -vx "$k" | tr '\n' ' ' | sed 's/ *$//')
    fi
  done
  sleep 120
done
stamp "all remaining run10 seeds evaluated"
