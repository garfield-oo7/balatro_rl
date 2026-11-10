#!/usr/bin/env bash
# shop04 panel queue (run thread mcp:4aa5a50a): one CSV writer at a time, in the handoff's order.
# Run from ~/jru/wt_launch on the Mac after every lane is done. Writes QUEUE_STEP / QUEUE_EXIT lines to its log.
set -u
cd ~/jru/wt_launch || exit 9
PY=~/jru/venvs/py-rust023/bin/python
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
OUT=runs/shop04_panels
mkdir -p "$OUT"
step() { echo "QUEUE_STEP $(date -u +%FT%TZ) $*"; }
step "plain rows"
$PY scripts/reevaluate.py --agents shop04c_s1 shop04c_s2 shop04c_s3 shop04s_s1 shop04s_s2 shop04s_s3 \
    --workers 12 --worker-threads 1 || { echo "QUEUE_EXIT 1 plain"; exit 1; }
step "shop04c arms A AS"
$PY scripts/rust_shop_panel.py --agents shop04c_s1 shop04c_s2 shop04c_s3 --arms A AS --workers 12 --worker-threads 1 \
    --out "$OUT/shop04c_A_AS_$STAMP" --record --entry "entry 44" || { echo "QUEUE_EXIT 2 shop04c"; exit 2; }
step "shop04s arm AS"
$PY scripts/rust_shop_panel.py --agents shop04s_s1 shop04s_s2 shop04s_s3 --arms AS --workers 12 --worker-threads 1 \
    --out "$OUT/shop04s_AS_$STAMP" --record --entry "entry 44" || { echo "QUEUE_EXIT 3 shop04s"; exit 3; }
echo "QUEUE_EXIT 0 $(date -u +%FT%TZ)"
