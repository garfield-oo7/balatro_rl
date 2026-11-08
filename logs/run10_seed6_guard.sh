#!/bin/bash
# amendment 4: seed 6 runs in lane B after seed 4
cd /home/lostcase/personal_projects/balatro_rl
until [ -f runs/run10_s4/final.zip ] && ! pgrep -f "run-name run10_s""4" >/dev/null; do sleep 60; done
systemctl --user reset-failed run10-laneB 2>/dev/null
exec bash scripts/run10_lanes.sh 6
