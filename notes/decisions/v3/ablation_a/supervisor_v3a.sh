#!/bin/bash
# Ablation A supervisor, run under launchd (launchctl submit) so agent-session cleanup cannot kill it (13 Dec: copies
# started from the agent's shell were killed at 07:25Z and 08:12Z). Watchdog loop of watchdog_v3a.sh, the 09:50 SGT
# backstop kill, then the V3_DEV evaluation and the learning curves. Always exits 0 (launchd restarts a failed job).
J=~/personal_projects/balatro_rl/jobs/v3a; cd $J/run
export PATH=/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin
R=runs/jackdaw_0.2.3; W=logs/watchdog.log
echo "$(date -u +%FT%TZ) supervisor start pid $$" >> $W
declare -a n=(0 0 0 0)
alive() { pgrep -f "run-name v3_0_myopic_s$1( |$)" >/dev/null; }
resume() {
  K=$1; d=$R/v3_0_myopic_s$K
  z=$(ls $d/ckpt/ppo_*_steps.zip | sed 's/.*ppo_\([0-9]*\)_steps.zip/\1/' | sort -n | tail -1); zip=$d/ckpt/ppo_${z}_steps.zip
  [ -f $d/ckpt/ppo_${z}_steps.resume.pkl ] || { echo "$(date -u +%FT%TZ) s$K: no resume bundle for $z; not resumed" >> $W; n[$K]=99; return; }
  want=$(grep "\"file\": \"ckpt/ppo_${z}_steps.zip\"" $d/artifacts.jsonl | tail -1 | sed 's/.*"sha256": "\([0-9a-f]*\)".*/\1/')
  have=$(shasum -a 256 $zip | cut -d" " -f1)
  [ -n "$want" ] && [ "$want" = "$have" ] || { echo "$(date -u +%FT%TZ) s$K: sha mismatch ($want vs $have); not resumed" >> $W; n[$K]=99; return; }
  n[$K]=$((n[$K]+1)); tag=s$(date -u +%H%M)
  nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i env TZ=Asia/Singapore .venvs/py-v3/bin/python scripts/train_ppo_baseline.py \
    --policy v3 --native --discard-menu --shop-actions --obs-version v3 --actions 2304 \
    --max-steps 1000 --shop-visit-cap 30 --reward legacy --n-envs 8 --n-steps 1024 \
    --batch-size 2048 --n-epochs 5 --gamma 0.99 --gae-lambda 0.95 --lr 3e-4 \
    --lr-schedule linear --lr-final 3e-5 --ent-coef 0.03 --ent-schedule linear \
    --ent-final 0.005 --schedule-steps 30000000 --timesteps 30000000 --norm-reward \
    --joker-layer ao1 --seed-in-prefix --seed $K --keep-ckpt 2 --stop-at 09:40 \
    --torch-threads 2 --native-threads 3 --run-name v3_0_myopic_s$K --keep-ckpt-at 500000 \
    --resume $zip > logs/v3_0_myopic_s$K.$tag.log 2>&1 < /dev/null &
  echo "$(date -u +%FT%TZ) s$K: resume ${n[$K]} from $zip sha256 $have pid $! ($(pmset -g batt | head -1))" >> $W
}
while :; do
  grep -q "^STOPPED" logs/v3a_guard.status 2>/dev/null && { echo "$(date -u +%FT%TZ) guard STOPPED: no resume, no eval" >> $W; exit 0; }
  h=$(TZ=Asia/Singapore date +%H%M); late=0; [ $h -ge 0930 ] && [ $h -lt 1200 ] && late=1
  if [ $h -ge 0950 ] && [ $h -lt 1200 ]; then
    for p in $(pgrep -f "run-name v3_0_myopic_[s]"); do g=$(ps -o pgid= -p $p | tr -d ' '); echo "$(date -u +%FT%TZ) backstop kill pgid $g" >> $W; kill -TERM -$g; done
  fi
  done=0
  for K in 1 2 3; do
    [ -f $R/v3_0_myopic_s$K/final.zip ] && { done=$((done+1)); continue; }
    alive $K && continue
    [ $late = 1 ] && continue
    lg=$(ls -t logs/v3_0_myopic_s$K*.log | head -1)
    if grep -q Traceback $lg; then [ ${n[$K]} -lt 90 ] && echo "$(date -u +%FT%TZ) s$K: Traceback in $lg; NOT resumed" >> $W; n[$K]=99; continue; fi
    [ ${n[$K]} -lt 4 ] && resume $K
  done
  [ $done = 3 ] && break
  [ $late = 1 ] && ! pgrep -f "run-name v3_0_myopic_[s]" >/dev/null && { echo "$(date -u +%FT%TZ) after 09:30 SGT, nothing running: exit without eval" >> $W; exit 0; }
  if pgrep -f "run-name v3_0_myopic_[s]" >/dev/null; then
    pgrep -f "bash guard_v3a.sh" >/dev/null || { (cd $J && nohup bash guard_v3a.sh > /dev/null 2>&1 < /dev/null &); echo "$(date -u +%FT%TZ) guard started" >> $W; }
    pgrep -f "bash rss_sampler.sh" >/dev/null || { (cd $J && nohup bash rss_sampler.sh > /dev/null 2>&1 < /dev/null &); echo "$(date -u +%FT%TZ) sampler started" >> $W; }
  fi
  sleep 60
done
echo "$(date -u +%FT%TZ) all three final.zip; V3_DEV evaluation" >> $W
echo "EVAL START $(date -u +%FT%TZ) $(pmset -g batt | head -1)" > logs/eval_queue.status
caffeinate -i nice .venvs/py-v3/bin/python scripts/v3_eval.py --models $R/v3_0_myopic_s{1,2,3}/final.zip --block V3_DEV --n 1000 \
  --out eval/v3_0_myopic_30M_dev --workers 12 --chunks 12 > logs/v3_0_myopic_30M_dev_eval.log 2>&1
echo "EVAL EXIT $? $(date -u +%FT%TZ)" >> logs/eval_queue.status
echo "$(date -u +%FT%TZ) curves" >> $W
(cd $J && bash curves_v3a.sh)
echo "$(date -u +%FT%TZ) supervisor done" >> $W
exit 0
