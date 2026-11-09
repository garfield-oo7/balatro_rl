#!/bin/bash
# W1 round 2: G3 (run07_s1/run10_s1 ckpt, 785001-785300) and G8 sequences (run07, run10, shop03; TRAIN7x0..3) on three
# routes (python-API: ~/jru/native_obs/venv patched wheel; python-dict: ~/jru/venvs/py-rust023 official wheel; native:
# agents/W1/venv with balatro_native built from agents/W1/wt). One queued job at a time. Python route --port wt (the
# native-wire mirror) for every env including shop03.
cd ~/jru/native_obs/final/w1
R=wt/notes/decisions/rust_port/native_obs/build/record_steps.py
CMP="venv/bin/python wt/notes/decisions/rust_port/native_obs/build/compare_steps.py"
C=~/jru/stage2_1113/ckpt
D=data/round2; mkdir -p $D/res
PYS=(../../venv/bin/python ~/jru/venvs/py-rust023/bin/python venv/bin/python)
ROUTES=(python python native)
TAGS=(api dict nat)
rec() { # name args...
  local name=$1; shift
  for i in 0 1 2; do
    local out=$D/${name}_${TAGS[$i]}.jsonl.gz
    if [ -f $D/${name}_${TAGS[$i]}.ok ]; then continue; fi
    ../../q.sh FINAL ${PYS[$i]} $R ${ROUTES[$i]} "$@" $out > $D/${name}_${TAGS[$i]}.log 2>&1
    rc=$?; echo "$(date +%T) rec $name ${TAGS[$i]} rc=$rc" >> $D/progress.txt
    [ $rc = 0 ] && touch $D/${name}_${TAGS[$i]}.ok
  done
  for p in "api nat" "dict nat" "api dict"; do set -- $p
    $CMP $D/${name}_$1.jsonl.gz $D/${name}_$2.jsonl.gz --json $D/res/${name}_$1_vs_$2.json > /dev/null 2>&1
    echo "$(date +%T) cmp $name $1-vs-$2 rc=$?" >> $D/progress.txt
  done
}
for e in run07 run10; do
  rec g3_${e} $e ckpt:$C/${e}_s1_final.zip 785001 300 --port wt
done
for e in run07 run10 shop03; do
  case $e in run07) DRV=sampled:$C/run07_s1_final.zip; B=789401;; run10) DRV=sampled:$C/run10_s1_final.zip; B=789501;;
             shop03) DRV=sampled:$HOME/jru/native_obs/ckpt/shop02_s1_final.zip; B=789601;; esac
  for w in 0 1 2 3; do
    rec g8_${e}_w$w $e $DRV $((B + 20 * w)) 4 --factory train --prefix TRAIN7x --index $w --seq 3 --search-max 25 --port wt
  done
done
$CMP $D/g3_run07_api.jsonl.gz $D/g3_run07_nat.jsonl.gz --inject-exc --json $D/res/ctl_inject_exc.json > /dev/null 2>&1; echo "positive inject_exc rc=$?" >> $D/progress.txt
for m in obs_bit obs_key mask table info reward term seed exc rng reset_seed ws_pre oc trunc_both trunc_tail missing_both bool_int exc_action dup; do
  $CMP $D/g3_run07_api.jsonl.gz $D/g3_run07_nat.jsonl.gz --corrupt $m --json $D/res/ctl_$m.json > /dev/null 2>&1; echo "control $m rc=$?" >> $D/progress.txt
done
echo ROUND2DONE >> $D/progress.txt
