#!/bin/bash
# Copy each new checkpoint (zip + .resume.pkl) of the live v3.1 copies to scratch before --keep-ckpt 2 prunes it,
# verified against the run's artifacts.jsonl sha256. Read-only on jobs/. Usage: copy_ckpts.sh DEST MAXSTEP SEEDS...
DEST=$1; MAX=$2; shift 2
R=$HOME/personal_projects/balatro_rl/jobs/v31/run/runs/jackdaw_0.2.3
while :; do
  left=0
  for K in "$@"; do
    d=$R/v3_1_s$K; mkdir -p $DEST/s$K
    grep -o '"file": "ckpt/ppo_[0-9]*_steps[.a-z]*", "run": "[^"]*", "sha256": "[0-9a-f]*"' $d/artifacts.jsonl 2>/dev/null |
    sed 's/"file": "ckpt\/\([^"]*\)".*"sha256": "\([0-9a-f]*\)"/\1 \2/' | while read f h; do
      st=${f#ppo_}; st=${st%%_*}; [ $st -gt $MAX ] && continue
      [ -f $DEST/s$K/$f ] && continue
      [ -f $d/ckpt/$f ] || continue
      cp $d/ckpt/$f $DEST/s$K/$f.tmp && [ "$(shasum -a 256 $DEST/s$K/$f.tmp | cut -d' ' -f1)" = "$h" ] &&
        mv $DEST/s$K/$f.tmp $DEST/s$K/$f && echo "$(date +%T) s$K $f ok" || rm -f $DEST/s$K/$f.tmp
    done
    last=$(ls $d/ckpt/ 2>/dev/null | sed -n 's/ppo_\([0-9]*\)_steps.zip/\1/p' | sort -n | tail -1)
    [ "${last:-0}" -le $MAX ] && left=1
  done
  [ $left = 0 ] && exit 0
  sleep 15
done
