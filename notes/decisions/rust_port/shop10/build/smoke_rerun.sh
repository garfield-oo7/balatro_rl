#!/bin/bash
# shop10: rerun of the lane smoke (plan 4.2, with the copy-2 crash and recovery) and the 4.3a identity smoke at the
# post-review code (review-diff r1 fixes changed the lane and shop10_check.py). Mac:
#   bash smoke_rerun.sh BUNDLE TAG     -> ~/jru/shop10_work/smoke_TAG/{wt,STATUS}, ~/jru/shop10_work/idsmoke_TAG
# STATUS gets one line per step with its exit code and ALLDONE at the end.
set -u
BUNDLE=${1:?bundle}; TAG=${2:?tag}
B=$HOME/jru/shop10_work/smoke_$TAG; rm -rf "$B"; mkdir -p "$B"; S=$B/STATUS; : > "$S"
st() { echo "$(date -u +%FT%TZ) $1 rc=$2" >> "$S"; }
cd "$B" && git clone -q -b jackdaw-rust-upgrade "$BUNDLE" wt && cd wt || { st clone 1; echo ALLDONE >> "$S"; exit 1; }
echo "commit $(git rev-parse HEAD) dirty $(git status --porcelain | wc -l)" >> "$S"
F=runs/jackdaw_0.2.3+scoreapi.597d581; L=$HOME/jru/wt_launch
for k in 1 2 3; do mkdir -p $F/shop04c_s$k; ln -s $L/$F/shop04c_s$k/final.zip $F/shop04c_s$k/final.zip; done
mkdir -p runs/jackdaw_0.2.3/drift_states
for k in 1 2 3; do ln -s $L/runs/jackdaw_0.2.3/drift_states/s$k.npz runs/jackdaw_0.2.3/drift_states/s$k.npz; done
shasum -a 256 -c notes/decisions/rust_port/shop05/start_models.sha256 > "$B/links.txt" 2>&1; st links $?
~/jru/venvs/py-rust023/bin/python scripts/machine.py >> "$S" 2>&1
SH=notes/decisions/rust_port/shop10/build/smoke_lanes.sh
DRY=1 bash $SH start > "$B/dry.txt" 2>&1; st dry $?
J=$F/shop10v_s2/ckpt/ppo_3052992_steps.json           # copy 2's first milestone (START 3002992 + 50,000)
( for i in $(seq 1 2400); do [ -e "$J" ] && break; sleep 0.5; done
  PID=$(pgrep -f "train_ppo_baseline.py --init-from runs/jackdaw_0.2.3\+scoreapi.597d581/shop04c_s2/final.zip")
  echo "$(date -u +%FT%TZ) sidecar seen; kill -KILL -- -$PID" > "$B/kill.txt"; kill -KILL -- "-$PID" ) &
bash $SH start > "$B/start.txt" 2>&1; st start $?
wait_lane() { for i in $(seq 1 720); do grep -q '^exit' $(ls -t logs/shop10/smoke_lane_$1_*.status | head -1) 2>/dev/null && return 0; sleep 5; done; return 1; }
wait_lane 2; st lane2-exited $?
bash $SH recover 2 > "$B/recover.txt" 2>&1; st recover2 $?
for k in 1 2 3; do wait_lane $k; st lane$k-done $?; done
for k in 1 2 3; do bash $SH check $k > "$B/check_$k.txt" 2>&1; st check$k $?; done
bash $SH recover 2 > "$B/recover_again.txt" 2>&1; rc=$?; grep -q "a recovery was already attempted" "$B/recover_again.txt"; st "second-recover-refused(rc=$rc,msg)" $?
for k in 1 2 3; do grep -h "steps/s\|fps" logs/shop10/shop10v_s$k.log | tail -1 >> "$B/speed.txt"; done
echo "dirty_after $(git status --porcelain | grep -v '^?? runs/' | wc -l)" >> "$S"
SMOKE_WT=$B/wt IDSMOKE_DIR=$HOME/jru/shop10_work/idsmoke_$TAG bash notes/decisions/rust_port/shop10/build/idsmoke.sh "$BUNDLE"; st idsmoke $?
cat $HOME/jru/shop10_work/idsmoke_$TAG/STATUS >> "$S"
echo ALLDONE >> "$S"
