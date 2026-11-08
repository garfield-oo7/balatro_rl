#!/bin/bash
# amendment 3: when run10_s1 finishes under the paused old launcher, stop that launcher and start lane A (seeds 3 5)
cd /home/lostcase/personal_projects/balatro_rl
until [ -f runs/run10_s1/final.zip ] && ! pgrep -f "run-name run10_s""1" >/dev/null; do sleep 30; done
echo "$(date -u +%FT%TZ) done run10_s1: $(tail -1 logs/run10_s1.log) (logged by the lane guard; old launcher was paused)" >> logs/campaign_launch.log
systemctl --user stop balatro-campaign.service
systemctl --user reset-failed balatro-campaign.service 2>/dev/null
systemd-run --user --unit=run10-laneA --same-dir bash scripts/run10_lanes.sh 3 5
echo "$(date -u +%FT%TZ) guard: lane A started"
