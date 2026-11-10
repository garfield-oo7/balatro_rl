#!/bin/bash
# W1: re-run every round-2 comparison and control with the final comparator (narrowed rw[1] exclusion), plus the
# format-1 refusal on round 1's G3 recordings (read only).
cd ~/jru/native_obs/agents/W1
CMP="venv/bin/python wt/notes/decisions/rust_port/native_obs/build/compare_steps.py"
D=data/round2; rm -f $D/res/*.json; : > $D/recompare.txt
for n in g3_run07 g3_run10 g8_run07_w0 g8_run07_w1 g8_run07_w2 g8_run07_w3 g8_run10_w0 g8_run10_w1 g8_run10_w2 g8_run10_w3 g8_shop03_w0 g8_shop03_w1 g8_shop03_w2 g8_shop03_w3; do
  for p in "api nat" "dict nat" "api dict"; do set -- $p
    $CMP $D/${n}_$1.jsonl.gz $D/${n}_$2.jsonl.gz --json $D/res/${n}_$1_vs_$2.json > /dev/null 2>&1; echo "cmp $n $1-vs-$2 rc=$?" >> $D/recompare.txt
  done
done
$CMP $D/g3_run07_api.jsonl.gz $D/g3_run07_nat.jsonl.gz --inject-exc --json $D/res/ctl_inject_exc.json > /dev/null 2>&1; echo "positive inject_exc rc=$?" >> $D/recompare.txt
for m in obs_bit obs_key mask table info reward term seed exc rng reset_seed ws_pre oc trunc_both trunc_tail missing_both bool_int exc_action dup; do
  $CMP $D/g3_run07_api.jsonl.gz $D/g3_run07_nat.jsonl.gz --corrupt $m --json $D/res/ctl_$m.json > /dev/null 2>&1; echo "control $m rc=$?" >> $D/recompare.txt
done
$CMP ../../data/g3ref/run07_ckpt_api.jsonl.gz ../../data/g3nat/run07_ckpt_native.jsonl.gz --json $D/res/ctl_format1.json > /dev/null 2>&1; echo "control format1 rc=$?" >> $D/recompare.txt
echo RECOMPAREDONE >> $D/recompare.txt
