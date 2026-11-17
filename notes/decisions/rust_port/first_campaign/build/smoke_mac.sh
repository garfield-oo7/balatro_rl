#!/usr/bin/env bash
# First Rust campaign, plan step 4 on the MacBook: training smoke and steps/s readings. Never evaluated; outputs under
# /tmp/jru/fc/ (the Mac's /tmp/jru -> ~/jru/tmpdata). Training deals only (TRAIN<seed>x<i>), no panel seed.
#   smoke_mac.sh one        1 copy, warm start from shop02_s1, 5 envs + 2 learner threads, 51,200 steps (20 rollouts,
#                           one checkpoint at 1,051,472), then --resume that checkpoint for one rollout
#   smoke_mac.sh two        2 copies side by side (s1, s2), NENVS envs each (default 5), 25,600 steps each
#   smoke_mac.sh three      3 copies side by side (s1-s3), NENVS envs each (default 3), 15,360 steps each
#   smoke_mac.sh old        the 42404f6 reference: 1 copy as "one" (no resume), py-42404f6 + the frozen scripts
# Each mode writes /tmp/jru/fc/<mode>.done when finished (the Linux side waits on it).
set -u
MODE=$1
WT=$HOME/jru/wt_first
RS=$HOME/jru/venvs/py-rust023/bin/python
F6=$HOME/jru/venvs/py-42404f6/bin/python
OLD=$HOME/jru/pre-rust-port/scripts
START=1001472
FLAGS="--shop-actions --discard-menu --actions 640 --seed-in-prefix --subproc --resume-lr 1e-4 --resume-ent-coef 0.01 --torch-threads 2"
export OMP_NUM_THREADS=1
mkdir -p /tmp/jru/fc/$MODE && cd /tmp/jru/fc/$MODE || exit 1
rm -f ../$MODE.done
t0=$(date +%s)
case $MODE in
  one)
    $RS $WT/scripts/train_ppo_baseline.py --init-from $WT/runs/shop02_s1/final.zip $FLAGS --n-envs 5 \
        --timesteps $((START + 51200)) --seed 1 --run-name fc_one > one.log 2>&1
    echo "exit $?" >> one.log
    $RS $WT/scripts/train_ppo_baseline.py --resume runs/jackdaw_0.2.3/fc_one/ckpt/ppo_1051472_steps.zip $FLAGS --n-envs 5 \
        --timesteps $((1051472 + 2560)) --seed 1 --run-name fc_one > resume.log 2>&1
    echo "exit $?" >> resume.log ;;
  two|three)
    if [ $MODE = two ]; then n=${NENVS:-5}; ks="1 2"; steps=25600; else n=${NENVS:-3}; ks="1 2 3"; steps=15360; fi
    for k in $ks; do
      $RS $WT/scripts/train_ppo_baseline.py --init-from $WT/runs/shop02_s$k/final.zip $FLAGS --n-envs $n \
          --timesteps $((START + steps)) --seed $k --run-name fc_${MODE}_s$k > s$k.log 2>&1 &
    done
    wait
    echo "envs per copy $n" > workers.txt ;;
  old)
    PYTHONPATH= $F6 $OLD/train_ppo_baseline.py --resume $WT/runs/shop02_s1/final.zip $FLAGS --n-envs 5 \
        --timesteps $((START + 51200)) --seed 1 --run-name fc_old > old.log 2>&1
    echo "exit $?" >> old.log ;;
esac
echo "wall $(( $(date +%s) - t0 )) s" > ../$MODE.done
