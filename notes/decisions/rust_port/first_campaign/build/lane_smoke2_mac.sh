#!/usr/bin/env bash
# Lane smoke round 2 (coordinator item 3b): TERM right after the first health gate, while the trainer is still
# training, then RECOVER=1. Native first (LANE_TOTAL 1,151,472), then the dict route (official wheel, 1,101,472).
# Measurement only. Writes /tmp/jru/fc_lane2_<route>.done.
set -u
cd ~/jru/wt_nlane
one() {   # one ROUTE RUNS TOTAL [NATIVE]
  local route=$1 R=$2 total=$3 LOGF=logs/first_campaign/shop03_lanes.log t0=$(date +%s) f=/tmp/jru/fc_lane2_$1
  rm -rf "$R"/shop03_s1 "$R"/shop03_s1.gates "$R"/shop03_s1.lock "$f".done
  : > $LOGF
  echo "$(date -u +%FT%TZ) load $(sysctl -n vm.loadavg)" > $f.load
  LANE_TOTAL=$total GATE_EVERY=50000 NATIVE=${4:-} nohup caffeinate -i scripts/shop03_mac_lanes.sh shop03 1 > logs/first_campaign/${route}_1.out 2>&1 &
  for i in $(seq 1 2000); do
    [ -e $R/shop03_s1.gates/health_s1_1051472.pass ] && break
    grep -qE "FIRED|broken|exited with an error|lane finished|cannot" $LOGF 2>/dev/null && break
    sleep 2
  done
  local ck=$(ls $R/shop03_s1/ckpt 2>/dev/null | tr '\n' ' ')
  kill -TERM "$(cat $R/shop03_s1.lock/pid)" 2>/dev/null
  sleep 8
  echo "$(date -u +%FT%TZ) TERM after first gate; ckpts then: $ck; lock $( [ -e $R/shop03_s1.lock ] && echo present || echo removed ); trainers $(pgrep -f 'train_ppo_baseline.py' | wc -l); final.zip $( [ -e $R/shop03_s1/final.zip ] && echo yes || echo no )" >> $f.load
  LANE_TOTAL=$total GATE_EVERY=50000 NATIVE=${4:-} RECOVER=1 caffeinate -i scripts/shop03_mac_lanes.sh shop03 1 > logs/first_campaign/${route}_2.out 2>&1
  echo "$(date -u +%FT%TZ) load $(sysctl -n vm.loadavg); lane exit $?" >> $f.load
  cp $LOGF $f.lanes.log
  echo "wall $(( $(date +%s) - t0 )) s" > $f.done
}
one native runs/jackdaw_0.2.3+scoreapi.597d581 1151472 1
one dict runs/jackdaw_0.2.3 1101472
