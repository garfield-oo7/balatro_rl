#!/usr/bin/env bash
# ft01 lanes (notes/decisions/ft01_preregistration.md, "Schedule and launch"): PPO fine-tune of the gapw01 clones with
# shop C in the loop, one seed after another in this lane. Usage: scripts/ft01_lanes.sh TOTAL K... (e.g. 1000000 1)
# Each seed resumes from its newest 50k checkpoint runs/ft01_sK/ckpt/ppo_<step>_steps.zip, or from the clone
# runs/gapw01_sK/final.zip when it has none; it is skipped when ckpt/ppo_<TOTAL>_steps.zip exists. final.zip is never a
# resume source: CheckpointCallback counts calls from 0 on every resume, so a resume from final.zip (1,003,520 steps)
# would shift the grid off 50k multiples and ppo_2000000_steps.zip would never be written (advisor revision check).
# runs/ft01_sK.lock (mkdir, atomic) stops two lanes taking one seed; after a reboot remove the stale lock first.
# RUNS_DIR overrides runs/ (tests); DRY=1 prints the command and takes no lock.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.balatro/bin/python
RUNS=${RUNS_DIR:-runs}
LOG=logs/campaign_launch.log
total=$1; shift
say() { if [ -n "${DRY:-}" ]; then echo "$*"; else echo "$(date -u +%FT%TZ) $*" >> "$LOG"; fi; }
for k in "$@"; do
  name="ft01_s$k"
  if [ -f "$RUNS/$name/ckpt/ppo_${total}_steps.zip" ]; then say "$name: ckpt/ppo_${total}_steps.zip exists, skip"; continue; fi
  src="$RUNS/gapw01_s$k/final.zip"; best=0
  for c in "$RUNS/$name"/ckpt/ppo_*_steps.zip; do
    [ -f "$c" ] || continue
    s=${c##*/ppo_}; s=${s%_steps.zip}
    if [ $((s % 50000)) -eq 0 ] && [ "$s" -gt "$best" ]; then best=$s; src=$c; fi
  done
  end=$((best + (total - best + 4095) / 4096 * 4096))     # whole 4,096-step rollouts
  say "$name: from $src ($best steps), ends at $end, last checkpoint ppo_$((best + (end - best) / 50000 * 50000))_steps.zip"
  cmd=($PY scripts/train_ppo_baseline.py --resume "$src" --timesteps "$total" --n-envs 8 --seed "$k" --discard-menu
       --discard-draws 6 --actions 640 --seed-in-prefix --subproc --shop C --shop-pool 4 --torch-threads 1 --run-name "$name")
  if [ -n "${DRY:-}" ]; then echo "${cmd[*]}"; continue; fi
  if ! mkdir "$RUNS/$name.lock" 2>/dev/null; then say "$name: locked by another lane, skip"; continue; fi
  log="logs/$name.log"; [ "$best" -gt 0 ] && log="logs/$name.resume.log"
  say "start $name from $src to $total"
  "${cmd[@]}" >> "$log" 2>&1
  say "done $name: $(tail -n 1 "$log")"
done
