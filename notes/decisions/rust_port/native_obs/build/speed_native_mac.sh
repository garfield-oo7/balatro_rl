#!/bin/bash
# Native-obs speed (plan section 5): checkpoint-driven steps/s, same method as score_api/build/speed_mac.sh.
# Arms: py = 42404f6 (Python engine, frozen checkout); api = Python stack on the patched wheel (API route, this branch);
# native = scripts/native_env (balatro_native). Seeds 785001.., STEPS per row, REPS repeats, arms interleaved, one
# process at a time (one q.sh slot). Usage (Mac): bash speed_native_mac.sh OUTDIR [STEPS] [REPS]
set -u
N=$HOME/jru/native_obs; W=$N/int/wt; K=$HOME/jru/stage2_1113/ckpt; B=$W/notes/decisions/rust_port/native_obs/build/bench_native.py
OUT=$1; STEPS=${2:-10000}; REPS=${3:-3}
mkdir -p "$OUT"; : > "$OUT/speed.jsonl"
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
load() { { echo "== $1 $(date "+%FT%T%z")"; uptime; ps -Ao pcpu,comm -r | head -8; ls $N/locks; } >> "$OUT/load.txt"; }
{ sysctl -n machdep.cpu.brand_string hw.perflevel0.physicalcpu hw.perflevel1.physicalcpu; } > "$OUT/machine.txt"
arm() {  # name python checkout native
  NATIVE=$4 "$2" "$B" "$3" "$ENV" "$K/${ENV}_s1_final.zip" 785001 "$STEPS" \
    | sed "s/^{/{\"arm\": \"$1\", \"rep\": $REP, /" >> "$OUT/speed.jsonl" 2>> "$OUT/err.log"
}
for REP in $(seq 1 "$REPS"); do
  load "before rep $REP"
  for ENV in run07 run10; do
    arm py "$HOME/jru/venvs/py-42404f6/bin/python" "$HOME/jru/pre-rust-port" 0
    arm api "$N/int/venv/bin/python" "$W" 0
    arm native "$N/int/venv/bin/python" "$W" 1
  done
done
load after
echo DONE >> "$OUT/load.txt"
