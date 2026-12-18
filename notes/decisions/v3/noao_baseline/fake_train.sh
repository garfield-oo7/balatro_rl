#!/bin/bash
# Dry-run stand-in for train_ppo_baseline.py (dryrun.sh). Reads --run-name and --resume; behaves as $DRY/mode_<run>
# says, one word per launch, consumed in order:
#   run       checkpoint, then train until killed (night 1 ends at the backstop: the recipe has no stop time)
#   crash     Traceback, exit 1            die     checkpoint, exit 1 (no Traceback)
#   early     no checkpoint, exit 1        finish  checkpoints to 30M, final.zip and its ledger line, exit 0
#   partial   a verified checkpoint, then a newer zip with no ledger line (a cut save), exit 1
#   stopguard checkpoint, write logs/guard.STOPPED (as the guard would), exit 1
#   stubborn  checkpoint, then train until SIGKILL (ignores SIGTERM)
while [ $# -gt 0 ]; do case $1 in --run-name) name=$2; shift;; --resume) res=$2; shift;; esac; shift; done
echo "$(cat "$FAKE_NOW") $name ${res:-fresh}" >> "$DRY/calls.log"
d=runs/jackdaw_1.3.0/$name
if [ -z "$res" ]; then mkdir -p runs/jackdaw_1.3.0; mkdir $d || { echo "FileExistsError $d"; exit 1; }; mkdir $d/ckpt; fi
m=$(head -1 "$DRY/mode_$name"); sed -i '' 1d "$DRY/mode_$name"
led() { echo "{\"file\": \"$1\", \"run\": \"$name\", \"sha256\": \"$(shasum -a 256 $d/$1 | cut -d' ' -f1)\"}" >> $d/artifacts.jsonl; }
ck() { echo p$1$RANDOM > $d/ckpt/ppo_$1_steps.resume.pkl; echo z$1$RANDOM > $d/ckpt/ppo_$1_steps.zip
       led ckpt/ppo_$1_steps.resume.pkl; led ckpt/ppo_$1_steps.zip; }
case $m in
  early) exit 1;;
  crash) echo "Traceback (most recent call last):"; exit 1;;
esac
ck $(( $(ls $d/ckpt | wc -l) * 1000 + 49152 ))
case $m in
  run)       while :; do sleep 0.2; done;;
  stubborn)  trap '' TERM; while :; do sleep 0.2; done;;
  die)       exit 1;;
  partial)   echo cut > $d/ckpt/ppo_99999999_steps.zip; echo cut > $d/ckpt/ppo_99999999_steps.resume.pkl; exit 1;;
  stopguard) echo "STOPPED dry: test" > logs/guard.STOPPED; exit 1;;
  finish)    for s in 5013504 10027008 15040512 20004864 25018368 30000000; do ck $s; done
             echo final > $d/final.zip; led final.zip; exit 0;;
esac
