#!/bin/bash
# W1 smoke: run10 and shop03 seq mode on api, dict, native; comparator positive and negative controls on run10.
cd ~/jru/native_obs/agents/W1
R=wt/notes/decisions/rust_port/native_obs/build/record_steps.py
CMP="venv/bin/python wt/notes/decisions/rust_port/native_obs/build/compare_steps.py"
C=~/jru/stage2_1113/ckpt
D=data/smoke; mkdir -p $D; rm -f $D/*
for e in run10 shop03; do
  if [ $e = run10 ]; then DRV=sampled:$C/run10_s1_final.zip; S0=789991; else DRV=sampled:$HOME/jru/native_obs/ckpt/shop02_s1_final.zip; S0=789995; fi
  A="$e $DRV $S0 2 --factory train --prefix TRAIN7x --index 1 --seq 2 --search-max 3 --port wt"
  ../../q.sh W1 ../../venv/bin/python $R python $A $D/${e}_api.jsonl.gz > $D/${e}_api.log 2>&1; echo "$e api rc=$?"
  ../../q.sh W1 ~/jru/venvs/py-rust023/bin/python $R python $A $D/${e}_dict.jsonl.gz > $D/${e}_dict.log 2>&1; echo "$e dict rc=$?"
  ../../q.sh W1 venv/bin/python $R native $A $D/${e}_nat.jsonl.gz > $D/${e}_nat.log 2>&1; echo "$e nat rc=$?"
  for b in dict nat; do $CMP $D/${e}_api.jsonl.gz $D/${e}_$b.jsonl.gz --json $D/cmp_${e}_$b.json > /dev/null 2>&1; echo "$e api-vs-$b rc=$?"; done
done
$CMP $D/run10_api.jsonl.gz $D/run10_nat.jsonl.gz --inject-exc --json $D/ctl_inject.json > /dev/null 2>&1; echo "positive inject_exc rc=$?"
for m in obs_bit obs_key mask table info reward term seed exc rng reset_seed ws_pre oc trunc_both trunc_tail missing_both bool_int exc_action dup; do
  $CMP $D/run10_api.jsonl.gz $D/run10_nat.jsonl.gz --corrupt $m --json $D/ctl_$m.json > $D/ctl_$m.out 2>&1; echo "control $m rc=$?"
done
echo SMOKEDONE
