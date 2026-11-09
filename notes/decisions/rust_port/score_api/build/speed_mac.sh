#!/bin/bash
# Speed gate A5, main row, Mac column: checkpoint-driven steps/s (bench_driver.py), one process at a time.
# Arms: py = 42404f6 (Python engine); 1 official 0.2.3; 2 local unpatched; 3 local patched, old route; 4 patched, API route.
# Drivers run07_s1 (run07 env) and run10_s1 (run10 env), reset seeds 780001.., STEPS env steps per row, REPS repeats,
# arms interleaved inside each repeat so load drift falls on every arm alike. Load logged before and after each repeat.
# Usage (on the Mac, from ~/jru/wt_sapi): bash tools/speed_mac.sh OUTDIR [STEPS] [REPS]
set -u
W=$HOME/jru/wt_sapi; V=$HOME/jru/venvs; K=$W/data/jru/stage2_1113/ckpt
OUT=$1; STEPS=${2:-10000}; REPS=${3:-3}
mkdir -p "$OUT"; : > "$OUT/speed.jsonl"
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
load() { { echo "== $1 $(date "+%FT%T%z")"; uptime; ps -Ao pcpu,comm -r | head -6; } >> "$OUT/load.txt"; }
{ sysctl -n machdep.cpu.brand_string hw.perflevel0.physicalcpu hw.perflevel1.physicalcpu; } > "$OUT/machine.txt"
arm() {  # name python checkout route
  BALATRO_SCORE_ROUTE=$4 "$2" -I "$W/tools/bench_driver.py" "$3" "$ENV" "$K/${ENV}_s1_final.zip" 780001 "$STEPS" \
    | sed "s/^{/{\"arm\": \"$1\", \"rep\": $REP, /" >> "$OUT/speed.jsonl" 2>> "$OUT/err.log"
}
for REP in $(seq 1 "$REPS"); do
  load "before rep $REP"
  for ENV in run07 run10; do
    arm py "$V/py-42404f6/bin/python" "$HOME/jru/pre-rust-port" auto
    arm 1 "$V/py-rust023/bin/python" "$W/port_612" auto
    arm 2 "$V/py-rust023-sapi-ctl/bin/python" "$W/port_612" auto
    arm 3 "$V/py-rust023-sapi-patched/bin/python" "$W/port_612" auto
    arm 4 "$V/py-rust023-sapi-patched/bin/python" "$W/port_api612" auto
  done
done
load after
echo DONE >> "$OUT/load.txt"
