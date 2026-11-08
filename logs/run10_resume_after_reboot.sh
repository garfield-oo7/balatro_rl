#!/bin/bash
# crash contingency (pre-registered): resume run10_s5 and run10_s6 from their last checkpoints after the 22 Oct 18:39 SGT reboot
cd /home/lostcase/personal_projects/balatro_rl
k=$1; ck=$2
echo "$(date -u +%FT%TZ) resume run10_s$k from $ck (reboot 2026-10-22T10:39Z)" >> logs/campaign_launch.log
.balatro/bin/python scripts/train_ppo_baseline.py --resume "$ck" --timesteps 5000000 --n-envs 8 --seed "$k" --subproc --torch-threads 1 \
  --discard-menu --discard-draws 6 --actions 640 --seed-in-prefix --run-name "run10_s$k" > "logs/run10_s$k.resume.log" 2>&1
echo "$(date -u +%FT%TZ) done run10_s$k: $(tail -1 logs/run10_s$k.resume.log)" >> logs/campaign_launch.log
