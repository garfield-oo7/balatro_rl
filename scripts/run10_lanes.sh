#!/usr/bin/env bash
# run10 in two lanes on the Linux box (amendment 3, owner approved 21 Oct): run10's discard feature leaves most
# cores idle under SubprocVecEnv lockstep (~2 of 8 busy), so two seeds train side by side. Recipe and flags are
# the frozen run10 ones (notes/decisions/run10_preregistration.md). Usage: scripts/run10_lanes.sh 2 4
# A seed is skipped if its final.zip exists; runs/<name>.lock (mkdir, atomic) stops two lanes taking one seed.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.balatro/bin/python
LOG=logs/campaign_launch.log
for k in "$@"; do
  name="run10_s$k"
  if [ -f "runs/$name/final.zip" ]; then echo "$name: final.zip exists, skipping" >> $LOG; continue; fi
  if ! mkdir "runs/$name.lock" 2>/dev/null; then echo "$name: locked by another lane, skipping" >> $LOG; continue; fi
  echo "$(date -u +%FT%TZ) start $name (lane $*)" >> $LOG
  $PY scripts/train_ppo_baseline.py --timesteps 5000000 --n-envs 8 --seed "$k" --subproc --torch-threads 1 \
    --discard-menu --discard-draws 6 --actions 640 --seed-in-prefix --run-name "$name" > "logs/$name.log" 2>&1
  echo "$(date -u +%FT%TZ) done $name: $(tail -1 "logs/$name.log")" >> $LOG
done
