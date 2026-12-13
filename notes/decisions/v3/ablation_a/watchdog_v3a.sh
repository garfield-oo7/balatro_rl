#!/bin/bash
# Ablation A watchdog (13 Dec, after an unexplained external kill of all three copies at 07:25:36Z): every 60 s, resume
# any copy that is gone without final.zip, from its newest checkpoint (zip sha256 = artifacts.jsonl line, .resume.pkl
# present), same ABLATION_A command + --resume, at most 4 resumes per copy. Never resumes a copy whose newest log has a
# Traceback, never after the guard stopped the run (STOPPED), never after 09:30 SGT. Keeps the guard and sampler alive.
J=~/personal_projects/balatro_rl/jobs/v3a; cd $J/run
R=runs/jackdaw_0.2.3; W=logs/watchdog.log
declare -a n=(0 0 0 0)
alive() { pgrep -f "run-name v3_0_myopic_s$1( |$)" >/dev/null; }
resume() {
  K=$1; d=$R/v3_0_myopic_s$K
  z=$(ls $d/ckpt/ppo_*_steps.zip | sed 's/.*ppo_\([0-9]*\)_steps.zip/\1/' | sort -n | tail -1); zip=$d/ckpt/ppo_${z}_steps.zip
  [ -f $d/ckpt/ppo_${z}_steps.resume.pkl ] || { echo "$(date -u +%FT%TZ) s$K: no resume bundle for $z; not resumed" >> $W; n[$K]=99; return; }
  want=$(grep "\"file\": \"ckpt/ppo_${z}_steps.zip\"" $d/artifacts.jsonl | tail -1 | sed 's/.*"sha256": "\([0-9a-f]*\)".*/\1/')
  have=$(shasum -a 256 $zip | cut -d" " -f1)
  [ -n "$want" ] && [ "$want" = "$have" ] || { echo "$(date -u +%FT%TZ) s$K: sha mismatch ($want vs $have); not resumed" >> $W; n[$K]=99; return; }
  n[$K]=$((n[$K]+1))
  nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i env TZ=Asia/Singapore .venvs/py-v3/bin/python scripts/train_ppo_baseline.py \
    --policy v3 --native --discard-menu --shop-actions --obs-version v3 --actions 2304 \
    --max-steps 1000 --shop-visit-cap 30 --reward legacy --n-envs 8 --n-steps 1024 \
    --batch-size 2048 --n-epochs 5 --gamma 0.99 --gae-lambda 0.95 --lr 3e-4 \
    --lr-schedule linear --lr-final 3e-5 --ent-coef 0.03 --ent-schedule linear \
    --ent-final 0.005 --schedule-steps 30000000 --timesteps 30000000 --norm-reward \
    --joker-layer ao1 --seed-in-prefix --seed $K --keep-ckpt 2 --stop-at 09:40 \
    --torch-threads 2 --native-threads 3 --run-name v3_0_myopic_s$K --keep-ckpt-at 500000 \
    --resume $zip > logs/v3_0_myopic_s$K.r${n[$K]}.log 2>&1 < /dev/null &
  echo "$(date -u +%FT%TZ) s$K: resume ${n[$K]} from $zip sha256 $have pid $! ($(pmset -g batt | head -1))" >> $W
}
while :; do
  grep -q "^STOPPED" logs/v3a_guard.status 2>/dev/null && { echo "$(date -u +%FT%TZ) guard STOPPED: watchdog exits" >> $W; exit 0; }
  h=$(TZ=Asia/Singapore date +%H%M); late=0; [ $h -ge 0930 ] && [ $h -lt 1200 ] && late=1
  done=0
  for K in 1 2 3; do
    [ -f $R/v3_0_myopic_s$K/final.zip ] && { done=$((done+1)); continue; }
    alive $K && continue
    [ $late = 1 ] && continue
    lg=$(ls -t logs/v3_0_myopic_s$K*.log | head -1)
    if grep -q Traceback $lg; then [ ${n[$K]} -lt 90 ] && echo "$(date -u +%FT%TZ) s$K: Traceback in $lg; NOT resumed" >> $W; n[$K]=99; continue; fi
    [ ${n[$K]} -lt 4 ] && resume $K
  done
  [ $done = 3 ] && { echo "$(date -u +%FT%TZ) all three final.zip: watchdog exits" >> $W; exit 0; }
  [ $late = 1 ] && ! pgrep -f "run-name v3_0_myopic_[s]" >/dev/null && { echo "$(date -u +%FT%TZ) after 09:30 SGT, nothing running: exits" >> $W; exit 0; }
  if pgrep -f "run-name v3_0_myopic_[s]" >/dev/null; then
    pgrep -f "bash guard_v3a.sh" >/dev/null || { (cd $J && nohup bash guard_v3a.sh > /dev/null 2>&1 < /dev/null &); echo "$(date -u +%FT%TZ) guard restarted" >> $W; }
    pgrep -f "bash rss_sampler.sh" >/dev/null || { (cd $J && nohup bash rss_sampler.sh > /dev/null 2>&1 < /dev/null &); echo "$(date -u +%FT%TZ) sampler restarted" >> $W; }
  fi
  sleep 60
done
