#!/usr/bin/env bash
# shop04 win panel (run thread mcp:4aa5a50a): deals 400000-402999, greedy, official wheel, never --record.
# shop04c with arm A, shop04s with arm AS (handoff 'Panels after training'). Run from ~/jru/wt_launch after the panel queue.
set -u
cd ~/jru/wt_launch || exit 9
PY=~/jru/venvs/py-rust023/bin/python
OUT=~/jru/shop04_work/win_panel
step() { echo "QUEUE_STEP $(date -u +%FT%TZ) $*"; }
step "shop04c arm A"
$PY scripts/rust_shop_panel.py --agents shop04c_s1 shop04c_s2 shop04c_s3 --arms A --seeds 3000 --seed-offset 400000 \
    --workers 12 --worker-threads 1 --chunks 10 --out "$OUT/shop04c" || { echo "QUEUE_EXIT 1 shop04c"; exit 1; }
step "shop04s arm AS"
$PY scripts/rust_shop_panel.py --agents shop04s_s1 shop04s_s2 shop04s_s3 --arms AS --seeds 3000 --seed-offset 400000 \
    --workers 12 --worker-threads 1 --chunks 10 --out "$OUT/shop04s" || { echo "QUEUE_EXIT 2 shop04s"; exit 2; }
echo "QUEUE_EXIT 0 $(date -u +%FT%TZ)"
