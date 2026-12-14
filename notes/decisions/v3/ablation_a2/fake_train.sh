#!/bin/bash
# Dry-run stand-in for train_ppo_baseline.py (dryrun.sh). Reads --run-name and --resume; behaves as $DRY/mode_<run>
# says, one word per launch, consumed in order: run (until $DRY/stop, then a stop-at bundle and exit 0), hang (ignores
# stop), crash (Traceback, exit 1), die (exit 1, no Traceback), finish (checkpoints to 30M, final.zip, exit 0).
while [ $# -gt 0 ]; do case $1 in --run-name) name=$2; shift;; --resume) res=$2; shift;; esac; shift; done
echo "$(cat "$FAKE_NOW") $name ${res:-fresh}" >> "$DRY/calls.log"
d=runs/jackdaw_0.2.3/$name
if [ -z "$res" ]; then mkdir -p $d || exit 1; mkdir $d/ckpt 2>/dev/null || { echo "FileExistsError $d"; exit 1; }; fi
m=$(head -1 "$DRY/mode_$name"); sed -i '' 1d "$DRY/mode_$name"
ck() { echo x$1$RANDOM > $d/ckpt/ppo_$1_steps.zip; touch $d/ckpt/ppo_$1_steps.resume.pkl
       echo "{\"file\": \"ckpt/ppo_$1_steps.zip\", \"sha256\": \"$(shasum -a 256 $d/ckpt/ppo_$1_steps.zip | cut -d' ' -f1)\"}" >> $d/artifacts.jsonl; }
ck $((RANDOM + 1000))
case $m in
  run)    until [ -f "$DRY/stop" ]; do sleep 0.2; done; ck 23000000; exit 0;;
  hang)   while :; do sleep 0.2; done;;
  crash)  echo "Traceback (most recent call last):"; exit 1;;
  die)    exit 1;;
  finish) for s in 5013504 10027008 15040512 20004864 25018368 30000000; do ck $s; done; echo final > $d/final.zip; exit 0;;
esac
