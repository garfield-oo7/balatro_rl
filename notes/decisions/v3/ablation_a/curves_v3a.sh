#!/bin/bash
# Learning curves (owner, 13 Dec): after Ablation A's V3_DEV evaluation, evaluate v3.0 and Ablation A checkpoints near
# 5M, 10M, 15M, 20M, 25M and the 30M finals on the first 200 V3_DEV deals (greedy, V3AO1), one --out per recipe and step.
# Starts no new evaluation after 09:30 SGT (the Mac window ends 10:00 SGT).
cd ~/personal_projects/balatro_rl/jobs/v3a/run
H=~/personal_projects/balatro_rl/jobs
st=logs/curves.status
until grep -q "EVAL EXIT\|NO EVAL" logs/eval_queue.status 2>/dev/null; do sleep 60; done
echo "CURVES START $(date -u +%FT%TZ)" > $st
pick() { ls $1/ckpt/ppo_*_steps.zip | sed -E 's/.*ppo_([0-9]+)_steps.zip/\1/' | sort -n | awk -v m=$2 '$1>=m{print; exit}'; }
for rec in "v3_0:$H/v3/run" "v3_0_myopic:$H/v3a/run"; do
  name=${rec%%:*}; root=${rec#*:}; R=$root/runs/jackdaw_0.2.3
  for m in 5000000 10000000 15000000 20000000 25000000 final; do
    [ "$(TZ=Asia/Singapore date +%H%M)" -ge 0930 ] && [ "$(TZ=Asia/Singapore date +%H%M)" -lt 1200 ] && { echo "STOP window $(date -u +%FT%TZ)" >> $st; exit 0; }
    models=(); tag=$m
    for K in 1 2 3; do
      d=$R/${name}_s$K
      if [ $m = final ]; then f=$d/final.zip; else s=$(pick $d $m); f=$d/ckpt/ppo_${s}_steps.zip; tag=$s; fi
      [ -f "$f" ] || { echo "SKIP $name $m: missing $f" >> $st; continue 2; }
      models+=("$f")
    done
    out=eval/curves/${name}_${tag}_dev200
    caffeinate -i nice .venvs/py-v3/bin/python scripts/v3_eval.py --models "${models[@]}" --block V3_DEV --n 200 \
      --out $out --workers 12 --chunks 12 > logs/curve_${name}_${tag}.log 2>&1
    echo "$name $tag exit $? $(date -u +%FT%TZ)" >> $st
  done
done
echo "CURVES DONE $(date -u +%FT%TZ)" >> $st
