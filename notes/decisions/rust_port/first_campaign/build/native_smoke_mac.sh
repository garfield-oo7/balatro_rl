#!/usr/bin/env bash
# First Rust campaign: --native training smoke on the MacBook, MEASUREMENT ONLY (coordinator, 10 Nov). Never evaluated;
# outputs under /tmp/jru/fc_native/. Training deals only (TRAIN<seed>x<i>), no panel seed.
# Code: ~/jru/wt_native_smoke = copy of the native thread's mirror ~/jru/native_obs/wire/wt (3db33a7; 1c6379c adds
# notes only). Python: the native thread's venv ~/jru/native_obs/int/venv (balatro_native _native.abi3.so sha256
# 715f9343..., native/ tree e0a29841 = 1c6379c's; jackdaw 0.2.3+scoreapi.597d581). Same flags as smoke_mac.sh's dict
# route (5 envs, 2 learner threads) plus --native, so the first update can be compared with /tmp/jru/fc/one/one.log.
#   native_smoke_mac.sh one     1 copy (s1), 30,720 steps (12 rollouts)
#   native_smoke_mac.sh three   3 copies side by side (s1-s3), 30,720 steps each
# Each mode writes /tmp/jru/fc_native/<mode>.done (wall seconds) and samples the Mac load every 60 s into load.txt.
set -u
MODE=$1
WT=$HOME/jru/wt_native_smoke
PY=$HOME/jru/native_obs/int/venv/bin/python
MODELS=$HOME/jru/wt_first/runs
START=1001472
STEPS=30720
FLAGS="--shop-actions --discard-menu --actions 640 --seed-in-prefix --subproc --resume-lr 1e-4 --resume-ent-coef 0.01 --torch-threads 2 --native"
export OMP_NUM_THREADS=1
mkdir -p /tmp/jru/fc_native/$MODE && cd /tmp/jru/fc_native/$MODE || exit 1
rm -f ../$MODE.done
( while :; do echo "$(date -u +%FT%TZ) $(sysctl -n vm.loadavg)" >> load.txt; sleep 60; done ) &
LOADER=$!
t0=$(date +%s)
case $MODE in
  one) ks="1" ;;
  three) ks="1 2 3" ;;
esac
PIDS=""
for k in $ks; do
  $PY $WT/scripts/train_ppo_baseline.py --init-from $MODELS/shop02_s$k/final.zip $FLAGS --n-envs 5 \
      --timesteps $((START + STEPS)) --seed $k --run-name fcn_${MODE}_s$k > s$k.log 2>&1 &
  PIDS="$PIDS $!"
done
wait $PIDS
kill $LOADER
ps -Ao %cpu,command | grep -c "[p]ython" > procs_after.txt
echo "wall $(( $(date +%s) - t0 )) s" > ../$MODE.done
