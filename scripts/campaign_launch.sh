#!/usr/bin/env bash
# run09/run10 campaign launcher (notes/decisions/run09_preregistration.md, run10_preregistration.md, the
# amendment rows in notes/decisions/run09_campaign.tsv). Trains one seed at a time on the Linux box, in this
# order: run09 arm B (run09m_s1..5, menu head starting at 6), run09 arm A as amended (run09_s1..5, 256-unit
# ReLU layers, lr 1e-4), run10 (run10_s1..5, discard menu). A seed whose final.zip exists is skipped, so the
# script can be restarted. Amendment 2 (owner, 20 Oct): arm A stops after seed 1, run10 follows. Logs: logs/<run>.log; this script's: logs/campaign_launch.log.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.balatro/bin/python
train() {
  local name=$1 seed=$2; shift 2
  if [ -f "runs/$name/final.zip" ]; then echo "$name: final.zip exists, skipping"; return; fi
  echo "$(date -u +%FT%TZ) start $name"
  $PY scripts/train_ppo_baseline.py --timesteps 5000000 --n-envs 8 --seed "$seed" --subproc --torch-threads 1 "$@" --run-name "$name" > "logs/$name.log" 2>&1
  echo "$(date -u +%FT%TZ) done $name: $(tail -1 "logs/$name.log")"
}
for k in 1 2 3 4 5; do train "run09m_s$k" "$k" --honest-menu --menu-init 6; done
for k in 1; do train "run09_s$k" "$k" --honest-menu --net-arch 256 256 --activation relu --lr 1e-4; done
for k in 1 2 3 4 5; do train "run10_s$k" "$k" --discard-menu --discard-draws 6 --actions 640 --seed-in-prefix; done
echo "$(date -u +%FT%TZ) campaign training finished"
