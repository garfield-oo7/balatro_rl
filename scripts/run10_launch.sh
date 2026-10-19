#!/usr/bin/env bash
# run10 launcher (notes/decisions/run10_preregistration.md): waits for run09's launcher to end, then
# trains run10_s1..5 one after the other. A seed whose final.zip exists is skipped. Logs: logs/run10_sK.log.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.balatro/bin/python
while pgrep -f run09_launch.sh > /dev/null || pgrep -f lookahead_shop_panel.py > /dev/null; do sleep 120; done
for k in 1 2 3 4 5; do
  name="run10_s$k"
  if [ -f "runs/$name/final.zip" ]; then echo "$name: final.zip exists, skipping"; continue; fi
  echo "$(date -u +%FT%TZ) start $name"
  $PY scripts/train_ppo_baseline.py --timesteps 5000000 --n-envs 8 --seed "$k" --discard-menu --discard-draws 6 --actions 640 --seed-in-prefix --subproc --torch-threads 1 --run-name "$name" > "logs/$name.log" 2>&1
  echo "$(date -u +%FT%TZ) done $name: $(tail -1 "logs/$name.log")"
done
echo "$(date -u +%FT%TZ) run10 training finished"
