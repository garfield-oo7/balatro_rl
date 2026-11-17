#!/bin/bash
# Stage 2 step 12 Mac batch: 6 processes, one per (env, driver), each the full 300 games 761001-761300 from a fresh
# process (so Linux's 30-game rerun of 761001-761030 starts from the same process state). Run on the Mac from
# ~/jru/port (an rsync copy of this worktree's scripts/, tests/ and notes/decisions/rust_port/; commit and dirty files in
# ~/jru/port/COMMIT):  nohup bash notes/decisions/rust_port/stage2/build/c12/mac_c12.sh > ~/jru/stage2_1113/c12.log 2>&1 &
set -u
cd ~/jru/port
O=~/jru/stage2_1113/c12
C=notes/decisions/rust_port/stage2/build/c12/c12_run.py
R="$HOME/.cache/jdvenvs/py-rust023/bin/python -I"
K=~/jru/stage2_1113/ckpt
export OMP_NUM_THREADS=1
mkdir -p $O
date; uptime
$R scripts/machine.py > $O/machine.txt 2>&1
for cfg in "lf B" "lm B" "ho B" "dm B"; do set -- $cfg
  $R $C $1 $2 761001 761300 $O/${1}_${2}.jsonl.gz > $O/${1}_${2}.log 2>&1 &
done
$R $C ho D 761001 761300 $O/ho_D.jsonl.gz $K/run07_s1_final.zip > $O/ho_D.log 2>&1 &
$R $C dm D 761001 761300 $O/dm_D.jsonl.gz $K/run10_s1_final.zip > $O/dm_D.log 2>&1 &
wait
date; uptime
echo DONE
