#!/usr/bin/env bash
# Native lane smoke (coordinator item 3b): measurement only. Two health gates (1,051,472 and 1,101,472), a TERM after
# the first, then RECOVER=1. Writes /tmp/jru/fc_nlane.done.
set -u
cd ~/jru/wt_nlane
rm -f /tmp/jru/fc_nlane.done
export LANE_TOTAL=1101472 GATE_EVERY=50000 NATIVE=1
R=runs/jackdaw_0.2.3+scoreapi.597d581
LOGF=logs/first_campaign/shop03_lanes.log
mkdir -p logs/first_campaign
t0=$(date +%s)
echo "$(date -u +%FT%TZ) load $(sysctl -n vm.loadavg)" > /tmp/jru/fc_nlane.load
nohup caffeinate -i scripts/shop03_mac_lanes.sh shop03 1 > logs/first_campaign/lane1.out 2>&1 &
for i in $(seq 1 600); do
  [ -e $R/shop03_s1.gates/health_s1_1051472.pass ] && break
  grep -qE "FIRED|broken|exited with an error|lane finished|cannot" $LOGF 2>/dev/null && break
  sleep 2
done
echo "$(date -u +%FT%TZ) first health gate: $(ls $R/shop03_s1.gates 2>/dev/null | tr '\n' ' ')" >> /tmp/jru/fc_nlane.load
sleep 10
kill -TERM "$(cat $R/shop03_s1.lock/pid)" 2>/dev/null
sleep 8
echo "after TERM: lock $( [ -e $R/shop03_s1.lock ] && echo present || echo removed ), trainers $(pgrep -f 'wt_nlane/scripts/train_ppo|train_ppo_baseline.py --init-from runs/shop02_s1' | wc -l)" >> /tmp/jru/fc_nlane.load
echo "$(date -u +%FT%TZ) load $(sysctl -n vm.loadavg)" >> /tmp/jru/fc_nlane.load
RECOVER=1 caffeinate -i scripts/shop03_mac_lanes.sh shop03 1 > logs/first_campaign/lane2.out 2>&1
echo "$(date -u +%FT%TZ) load $(sysctl -n vm.loadavg)" >> /tmp/jru/fc_nlane.load
echo "wall $(( $(date +%s) - t0 )) s" > /tmp/jru/fc_nlane.done
