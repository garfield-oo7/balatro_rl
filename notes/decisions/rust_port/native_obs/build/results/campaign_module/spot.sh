#!/bin/bash
# Spot check: campaign module (c25bdbf6, 7b436e5) native recordings vs the accepted run's API-route recordings.
cd ~/jru/native_obs/final/w1
CAMP=~/jru/native_obs/campaign
PY=$CAMP/venv/bin/python; R=wt/notes/decisions/rust_port/native_obs/build/record_steps.py
CMP="venv/bin/python wt/notes/decisions/rust_port/native_obs/build/compare_steps.py"
D=data/round2; O=$CAMP/spot; mkdir -p $O; S=$O/progress.txt; : > $S
C=~/jru/stage2_1113/ckpt
one() { name=$1; shift
  ../../q.sh SPOT $PY $R native "$@" --port $CAMP/wt $O/${name}_nat.jsonl.gz > $O/${name}_nat.log 2>&1; echo "rec $name rc=$?" >> $S
  $CMP $D/${name}_api.jsonl.gz $O/${name}_nat.jsonl.gz --json $O/${name}_api_vs_campaign.json > /dev/null 2>&1; echo "cmp $name rc=$?" >> $S
}
one g3_run07 run07 ckpt:$C/run07_s1_final.zip 785001 300 &
one g3_run10 run10 ckpt:$C/run10_s1_final.zip 785001 300 &
wait
one g8_run10_w0 run10 sampled:$C/run10_s1_final.zip 789501 4 --factory train --prefix TRAIN7x --index 0 --seq 3 --search-max 25 &
one g8_shop03_w0 shop03 sampled:$HOME/jru/native_obs/ckpt/shop02_s1_final.zip 789601 4 --factory train --prefix TRAIN7x --index 0 --seq 3 --search-max 25 &
wait; echo DONE >> $S
