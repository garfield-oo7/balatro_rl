#!/bin/bash
# Stage 2 step 12 Linux rerun: 30 games per (env, driver), 761001-761030, one process at a time on core 5.
set -u
W=/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade
C=$W/notes/decisions/rust_port/stage2/build/c12/c12_run.py
R="taskset -c 5 env OMP_NUM_THREADS=1 $HOME/.cache/jdvenvs/py-rust023/bin/python -I"
O=/tmp/jru/stage2_1113/c12_linux; K=/tmp/jru/stage2_1113/ckpt
mkdir -p $O
for cfg in "lf B" "lm B" "ho B" "dm B"; do set -- $cfg
  $R $C $1 $2 761001 761030 $O/${1}_${2}.jsonl.gz > $O/${1}_${2}.log 2>&1
done
$R $C ho D 761001 761030 $O/ho_D.jsonl.gz $K/run07_s1_final.zip > $O/ho_D.log 2>&1
$R $C dm D 761001 761030 $O/dm_D.jsonl.gz $K/run10_s1_final.zip > $O/dm_D.log 2>&1
echo DONE
