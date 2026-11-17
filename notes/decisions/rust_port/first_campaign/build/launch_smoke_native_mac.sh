#!/usr/bin/env bash
# Native lane smoke on the campaign module (coordinator, 10 Nov): measurement only, run from a git clone of the branch
# made from a bundle (~/jru/wt_launch_smoke), python ~/jru/native_obs/campaign/venv. LANE_TOTAL 1,151,472, gates every
# 50k, TERM right after the first health gate while training, then RECOVER=1. Checks that the manifest names
# repo_commit and native_tree (not null) and records the loaded module's sha256. Writes /tmp/jru/fc_launch.done.
#   launch_smoke_native_mac.sh EXPECTED_MODULE_SHA256
set -u
EXPECT=${1:?expected module sha256}
cd ~/jru/wt_launch_smoke
PY=$HOME/jru/native_obs/campaign/venv/bin/python
R="runs/jackdaw_$($PY -c 'from importlib.metadata import version; print(version("jackdaw"))')"
F=/tmp/jru/fc_launch
LOGF=logs/first_campaign/shop03_lanes.log
rm -f $F.done; mkdir -p logs/first_campaign
GOT=$($PY -c 'import hashlib; from balatro_native import _native; print(hashlib.sha256(open(_native.__file__,"rb").read()).hexdigest())')
echo "$(date -u +%FT%TZ) module $GOT (expected $EXPECT) $( [ "$GOT" = "$EXPECT" ] && echo MATCH || echo MISMATCH ); repo $(git rev-parse HEAD); native tree $(git rev-parse HEAD:native); load $(sysctl -n vm.loadavg)" > $F.load
[ "$GOT" = "$EXPECT" ] || { echo "wall 0 s (module mismatch)" > $F.done; exit 1; }
t0=$(date +%s)
LANE_TOTAL=1151472 GATE_EVERY=50000 NATIVE=1 PY=$PY nohup caffeinate -i scripts/shop03_mac_lanes.sh shop03 1 > logs/first_campaign/launch_1.out 2>&1 &
for i in $(seq 1 600); do
  [ -e $R/shop03_s1.gates/health_s1_1051472.pass ] && break
  grep -qE "FIRED|broken|exited with an error|lane finished|cannot" $LOGF 2>/dev/null && break
  sleep 2
done
ck=$(ls $R/shop03_s1/ckpt 2>/dev/null | tr '\n' ' ')
kill -TERM "$(cat $R/shop03_s1.lock/pid)" 2>/dev/null
sleep 8
echo "$(date -u +%FT%TZ) TERM after first gate; ckpts then: $ck; lock $( [ -e $R/shop03_s1.lock ] && echo present || echo removed ); trainers $(pgrep -f 'wt_launch_smoke.*train_ppo|train_ppo_baseline.py --init-from runs/shop02_s1|train_ppo_baseline.py --resume runs/jackdaw' | wc -l); final.zip $( [ -e $R/shop03_s1/final.zip ] && echo yes || echo no )" >> $F.load
LANE_TOTAL=1151472 GATE_EVERY=50000 NATIVE=1 PY=$PY RECOVER=1 caffeinate -i scripts/shop03_mac_lanes.sh shop03 1 > logs/first_campaign/launch_2.out 2>&1
echo "$(date -u +%FT%TZ) lane exit $?; load $(sysctl -n vm.loadavg)" >> $F.load
$PY -c "
import json; m = json.load(open('$R/shop03_s1/manifest.json')); e = m['engine']
print('manifest engine:', json.dumps({k: e.get(k) for k in ('route', 'module_sha256', 'repo_commit', 'native_tree', 'native_dirty', 'jackdaw_source_commit', 'threads')}))
print('manifest ok:', bool(e.get('repo_commit')) and bool(e.get('native_tree')) and e.get('module_sha256') == '$EXPECT' and not e.get('native_dirty'))
print('recoveries:', len(m.get('recoveries', [])), 'init_from', m['init_from']['sha256'][:12], 'anchor', m.get('milestone_anchor'))" >> $F.load 2>&1
cp $LOGF $F.lanes.log
grep -h '"health"' logs/first_campaign/checks.jsonl >> $F.load
echo "wall $(( $(date +%s) - t0 )) s" > $F.done
