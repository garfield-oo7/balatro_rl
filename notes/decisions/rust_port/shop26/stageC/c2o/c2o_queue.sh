#!/usr/bin/env bash
# shop26 Stage C2-O training queue (prereg 5.4; lanes as C1, scripts/shop26c_mac_lanes.sh): the 30 seed-slot lanes
# shop26c2p<slot> and shop26c2o<slot>, slots 1-5, lineages 1-3, at most MAXJ side by side (default 3, as C1's waves).
# Order: slot 1..5, then lineage 1..3, then P before O. Each lane writes logs/shop26c/<run>_s<K>.out and .exit.
# A lane exits non-zero, or a lanes log shows FIRED/FAULT: no new lane starts (running lanes finish); the queue ends
# with STOPPED in logs/shop26c/c2o_queue.log. Run from the run copy, under nohup caffeinate, with PY, MODULE_SHA256,
# C2_RECEIPT and C2_RECEIPT_SHA256 exported. bash 3.2 compatible (no wait -n). A lane with an .exit file is skipped.
set -u
cd "$(dirname "$0")/run"
MAXJ=${MAXJ:-3}
Q=logs/shop26c/c2o_queue.log
mkdir -p logs/shop26c
say() { echo "$(date -u +%FT%TZ) $*" >> "$Q"; }
items=()
for slot in 1 2 3 4 5; do for k in 1 2 3; do items+=("shop26c2p$slot $k" "shop26c2o$slot $k"); done; done
pids=()
running() { local n=0 p; for p in ${pids[@]+"${pids[@]}"}; do kill -0 "$p" 2> /dev/null && n=$((n + 1)); done; echo $n; }
bad() {
  local f
  for f in logs/shop26c/shop26c2*_s*.exit; do [ -e "$f" ] && [ "$(cat "$f")" != 0 ] && { echo "$f exit $(cat "$f")"; return 0; }; done
  grep -h "FIRED\|FAULT" logs/shop26c/shop26c2*_lanes.log 2> /dev/null | head -1 | grep . && return 0
  return 1
}
say "queue start: ${#items[@]} lanes, MAXJ $MAXJ"
for it in "${items[@]}"; do
  set -- $it; run=$1; k=$2
  if [ -e "logs/shop26c/${run}_s$k.exit" ]; then say "skip $run s$k (exit file present)"; continue; fi
  while [ "$(running)" -ge "$MAXJ" ]; do sleep 30; done
  if why=$(bad); then say "STOPPED before $run s$k: $why"; while [ "$(running)" -gt 0 ]; do sleep 30; done; exit 1; fi
  sh -c "scripts/shop26c_mac_lanes.sh $run $k > logs/shop26c/${run}_s$k.out 2>&1; echo \$? > logs/shop26c/${run}_s$k.exit" &
  pids+=($!)
  say "start $run s$k (pid $!)"
  sleep 5
done
while [ "$(running)" -gt 0 ]; do sleep 30; done
if why=$(bad); then say "STOPPED at the end: $why"; exit 1; fi
say "queue done"
