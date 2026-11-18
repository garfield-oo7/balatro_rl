#!/bin/bash
# shop25 Stage B chunk runner. Usage: runner.sh PY WORKERS QUEUE
# QUEUE: tab-separated lines "chunk start n out" (out relative to jobs/shop25/). Re-read before each chunk, so chunks
# can be appended (write-new-then-mv). The first chunk whose out folder does not exist yet runs next (a running,
# finished or killed chunk's folder exists).
# A file STOP_<queue name> in jobs/shop25/logs stops the runner before its next chunk. Each chunk: both Stage B arms,
# three copies, --shop25-production B, --fresh; DONE or FAILED in its out.
PY=$1; W=$2; Q=$3
J=~/personal_projects/balatro_rl/jobs/shop25
STOP=$J/logs/STOP_$(basename "$Q" .tsv)
cd $J/run || exit 1
$PY scripts/machine.py
while true; do
  [ -e "$STOP" ] && { echo "$(date -u +%FT%TZ) STOP file: exiting"; exit 0; }
  line=$(while IFS=$'\t' read -r c s n o; do [ -z "$c" ] && continue; [ "${c:0:1}" = "#" ] && continue
         if [ ! -e "$J/$o" ]; then echo "$c $s $n $o"; break; fi
         done < "$Q")
  [ -z "$line" ] && { echo "$(date -u +%FT%TZ) queue empty: exiting"; exit 0; }
  read -r c s n o <<< "$line"
  echo "$(date -u +%FT%TZ) chunk $c start $s n $n out $o"
  $PY scripts/rust_shop_panel.py --agents shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2 --arms LH2RAOa4 LH2RRAOa4 \
    --seeds "$n" --seed-offset "$s" --workers "$W" --chunks 10 --out "$J/$o" --fresh --shop25-production B \
    > "$J/logs/chunk_$c.log" 2>&1 && touch "$J/$o/DONE" || { mkdir -p "$J/$o"; touch "$J/$o/FAILED"; }
  echo "$(date -u +%FT%TZ) chunk $c ended: $(ls $J/$o | tr '\n' ' ')"
done
