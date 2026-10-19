#!/usr/bin/env bash
# run09 campaign launcher (notes/decisions/run09_preregistration.md): waits for the step 0 panel to
# finish, then trains arm A (run09_s1..5) and arm B (run09m_s1..5) one seed after the other on the Linux
# box. A seed whose final.zip exists is skipped, so the script can be restarted. Logs: logs/<run>.log.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.balatro/bin/python
while pgrep -f lookahead_shop_panel.py > /dev/null; do sleep 60; done
train() {
  local name=$1 seed=$2; shift 2
  if [ -f "runs/$name/final.zip" ]; then echo "$name: final.zip exists, skipping"; return; fi
  echo "$(date -u +%FT%TZ) start $name"
  $PY scripts/train_ppo_baseline.py --timesteps 5000000 --n-envs 8 --seed "$seed" --honest-menu --subproc --torch-threads 1 "$@" --run-name "$name" > "logs/$name.log" 2>&1
  echo "$(date -u +%FT%TZ) done $name: $(tail -1 "logs/$name.log")"
}
for k in 1 2 3 4 5; do train "run09_s$k" "$k" --net-arch 256 256 --activation relu; done
for k in 1 2 3 4 5; do train "run09m_s$k" "$k" --menu-init 6; done
echo "$(date -u +%FT%TZ) run09 campaign training finished"
