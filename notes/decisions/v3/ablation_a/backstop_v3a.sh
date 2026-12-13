#!/bin/bash
# Kill any Ablation A copy still running at 09:50 SGT (its --stop-at 09:40 should have stopped it at an update boundary).
until [ "$(TZ=Asia/Singapore date +%H%M)" -ge 0950 ] && [ "$(TZ=Asia/Singapore date +%H%M)" -lt 1200 ]; do sleep 30; done
for p in $(pgrep -f "run-name v3_0_myopic_[s]"); do g=$(ps -o pgid= -p $p | tr -d ' '); echo "backstop kill pgid $g $(date -u +%FT%TZ)" >> ~/personal_projects/balatro_rl/jobs/v3a/run/logs/backstop.log; kill -TERM -$g; done
